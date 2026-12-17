"""Unified text-chat adapters; custom endpoints are operator-controlled."""

import asyncio
import logging
import hashlib
import ipaddress
import json
import socket
import ssl
import certifi
import time
from dataclasses import dataclass, field
from urllib.parse import urlsplit
import httpx
from fastapi import HTTPException
from .config import settings
from prometheus_client import Counter

CIRCUIT_EVENTS = Counter(
    "modelaxis_circuit_events_total", "Provider breaker events", ["outcome"]
)
from .models import Credential
from .security import cipher, redis_client

# Load the same CA bundle as HTTPX trust_env=False once at startup.
# Clients, cookies, authorization and connections remain request scoped.
_TLS = ssl.create_default_context(cafile=certifi.where())

ENDPOINTS = {
    "openai": "https://api.openai.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "groq": "https://api.groq.com/openai/v1",
    "deepseek": "https://api.deepseek.com",
    "anthropic": "https://api.anthropic.com/v1",
}


@dataclass
class Model:
    id: str
    provider: str
    name: str
    input_micros: float = 0
    output_micros: float = 0
    local: bool = True
    context_length: int | None = None
    capabilities: list[str] = field(default_factory=lambda: ["text", "streaming"])
    availability: str = "configured; not probed"


def endpoints():
    return {**ENDPOINTS, **json.loads(settings().custom_provider_endpoints)}


def catalogue():
    models = [
        Model(f"ollama/{n.strip()}", "ollama", n.strip())
        for n in settings().ollama_models.split(",")
        if n.strip()
    ]
    for entry in settings().openai_models.split(","):
        if entry.strip():
            name, inp, out = entry.split(":")
            models.append(
                Model(f"openai/{name}", "openai", name, float(inp), float(out), False)
            )
    for entry in json.loads(settings().model_catalogue_json):
        if not all(key in entry for key in ("input_micros", "output_micros")):
            raise ValueError(
                "Cloud catalogue entries require explicit input/output pricing"
            )
        model = Model(**entry)
        if (
            model.provider not in endpoints()
            or model.input_micros < 0
            or model.output_micros < 0
        ):
            raise ValueError("Invalid operator model catalogue")
        if model.id.startswith("ollama/") or any(
            item.id == model.id for item in models
        ):
            raise ValueError(
                "Catalogue model IDs must be unique and cannot shadow local models"
            )
        model.local = False
        models.append(model)
    import math

    if len(set(m.id for m in models)) != len(models) or any(
        not m.name.strip()
        or not m.id.strip()
        or len(m.id) > 100
        or any(not math.isfinite(x) or x < 0 for x in (m.input_micros, m.output_micros))
        for m in models
    ):
        raise ValueError("Model IDs must be unique and prices finite and nonnegative")
    return models


def registered(db):
    from .models import RegistryEntry
    from sqlalchemy import select

    models = catalogue()
    used = {m.id for m in models}
    for row in db.scalars(select(RegistryEntry).order_by(RegistryEntry.id)):
        if row.id in used:
            raise ValueError("Duplicate deployment and registry ID")
        models.append(Model(id=row.id, local=False, **row.spec))
    return models


def permitted(db):
    from .models import OperatorBlock
    from sqlalchemy import select

    blocked = {
        (b.kind, b.target)
        for b in db.scalars(
            select(OperatorBlock).where(OperatorBlock.kind.in_(["provider", "model"]))
        )
    }
    return [
        m
        for m in registered(db)
        if ("model", m.id) not in blocked and ("provider", m.provider) not in blocked
    ]


def connection(model, workspace, db):
    from .models import OperatorBlock

    if any(
        db.get(OperatorBlock, pair)
        for pair in [
            ("workspace", workspace),
            ("model", model.id),
            ("provider", model.provider),
        ]
    ):
        raise HTTPException(403, "Resource suspended by operator")
    if model.provider == "ollama":
        return settings().ollama_url.rstrip("/"), "ollama"
    cred = db.get(Credential, (workspace, model.provider))
    if not cred:
        raise HTTPException(
            422, f"Add a {model.provider} provider key in workspace settings"
        )
    return endpoints()[model.provider].rstrip("/"), cipher().decrypt(
        cred.ciphertext.encode()
    ).decode()


class ProviderError(Exception):
    def __init__(self, message="Provider request failed", status=502, uncertain=False):
        super().__init__(message)
        self.status = status
        self.uncertain = uncertain


_circuits = {}


def circuit(base, key, failed=None, *, model=""):
    if failed is not None:
        CIRCUIT_EVENTS.labels("failed" if failed else "succeeded").inc()
    name = (
        "circuit:" + hashlib.sha256(json.dumps([base, key, model]).encode()).hexdigest()
    )
    now = time.time()
    if settings().redis_url:
        from redis import RedisError

        try:
            r = redis_client(settings().redis_url)
            if failed is None:
                if int(r.get(name) or 0) >= settings().circuit_failures:
                    raise ProviderError("Provider circuit is open", 503)
            elif failed:
                r.eval(
                    "local n=redis.call('INCR',KEYS[1]); redis.call('EXPIRE',KEYS[1],ARGV[1]); return n",
                    1,
                    name,
                    settings().circuit_cooldown,
                )
            else:
                r.delete(name)
        except RedisError as exc:
            CIRCUIT_EVENTS.labels("store_error").inc()
            if failed is None:
                raise ProviderError("Circuit store unavailable", 503) from exc
            # Once dispatched, a telemetry failure cannot authorize another
            # provider call or change a known result into an ambiguous one.
            logging.getLogger(__name__).warning("provider_circuit_update_unavailable")
    else:
        count, until = _circuits.get(name, (0, 0))
        if until < now:
            count = 0
        if failed is None and count >= settings().circuit_failures:
            raise ProviderError("Provider circuit is open", 503)
        if failed is not None:
            _circuits[name] = (
                count + 1 if failed else 0,
                now + settings().circuit_cooldown,
            )


async def secure_target(base, path, headers):
    if base not in [
        v.rstrip("/") for v in json.loads(settings().custom_provider_endpoints).values()
    ]:
        return base + path, headers, {}
    parsed = urlsplit(base)
    if (
        parsed.scheme != "https"
        or parsed.hostname not in settings().custom_provider_hosts.split(",")
        or parsed.port not in (None, 443)
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ProviderError("Custom endpoint violates operator allowlist", 403)
    try:
        addresses = await asyncio.to_thread(
            socket.getaddrinfo, parsed.hostname, 443, 0, socket.SOCK_STREAM
        )
    except OSError as exc:
        raise ProviderError("Custom endpoint DNS lookup failed") from exc
    ips = sorted({item[4][0] for item in addresses})
    if not ips or any(not ipaddress.ip_address(ip).is_global for ip in ips):
        raise ProviderError("Custom endpoint resolved to a non-public address", 403)
    ip = ips[0]
    authority = f"[{ip}]" if ":" in ip else ip
    return (
        f"https://{authority}{parsed.path}{path}",
        {**headers, "Host": parsed.hostname},
        {"sni_hostname": parsed.hostname},
    )


def contract(base, key, payload, streaming=False):
    if base != ENDPOINTS["anthropic"]:
        return (
            "/chat/completions",
            {"Authorization": f"Bearer {key}"},
            {
                **payload,
                "stream": streaming,
                **({"stream_options": {"include_usage": True}} if streaming else {}),
            },
        )
    body = {
        k: payload[k] for k in ("model", "max_tokens", "temperature") if k in payload
    }
    body.update(
        messages=[m for m in payload["messages"] if m["role"] != "system"],
        stream=streaming,
    )
    system = "\n".join(
        m["content"] for m in payload["messages"] if m["role"] == "system"
    )
    if system:
        body["system"] = system
    return "/messages", {"x-api-key": key, "anthropic-version": "2023-06-01"}, body


def anthropic_completion(data):
    u = data.get("usage", {})
    inp = (
        u.get("input_tokens", 0)
        + u.get("cache_creation_input_tokens", 0)
        + u.get("cache_read_input_tokens", 0)
    )
    out = u.get("output_tokens", 0)
    return {
        "id": data["id"],
        "object": "chat.completion",
        "created": int(time.time()),
        "model": data["model"],
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": "".join(c.get("text", "") for c in data["content"]),
                },
                "finish_reason": "length"
                if data.get("stop_reason") == "max_tokens"
                else "stop",
            }
        ],
        "usage": {
            "prompt_tokens": inp,
            "completion_tokens": out,
            "total_tokens": inp + out,
        },
    }


async def complete(base, key, payload):
    circuit(base, key, model=payload.get("model", ""))
    path, headers, body = contract(base, key, payload)
    url, headers, extensions = await secure_target(base, path, headers)
    try:
        async with (
            asyncio.timeout(min(settings().provider_timeout, 120)),
            httpx.AsyncClient(
                verify=_TLS,
                timeout=httpx.Timeout(settings().provider_timeout, connect=5),
                follow_redirects=False,
                trust_env=False,
            ) as client,
        ):
            for attempt in range(3):
                response = await client.post(
                    url, headers=headers, json=body, extensions=extensions
                )
                if response.status_code not in (429, 503) or attempt == 2:
                    break
                await asyncio.sleep(0.15 * 2**attempt)
            response.raise_for_status()
            data = response.json()
            if base == ENDPOINTS["anthropic"]:
                data = anthropic_completion(data)
            if not data.get("choices"):
                raise ValueError("Missing choices")
            circuit(base, key, False, model=payload.get("model", ""))
            return data
    except (TimeoutError, httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        circuit(base, key, True, model=payload.get("model", ""))
        raise ProviderError(
            status=getattr(getattr(exc, "response", None), "status_code", 502),
            uncertain=not isinstance(
                exc, (httpx.HTTPStatusError, httpx.ConnectError, httpx.ConnectTimeout)
            ),
        ) from exc


async def stream(base, key, payload):
    circuit(base, key, model=payload.get("model", ""))
    path, headers, body = contract(base, key, payload, True)
    url, headers, extensions = await secure_target(base, path, headers)
    usage = {"prompt_tokens": 0, "completion_tokens": 0}
    identifier = ""
    done = False
    try:
        async with (
            asyncio.timeout(min(settings().provider_timeout, 120)),
            httpx.AsyncClient(
                verify=_TLS,
                timeout=httpx.Timeout(settings().provider_timeout, connect=5),
                follow_redirects=False,
                trust_env=False,
            ) as client,
        ):
            async with client.stream(
                "POST", url, headers=headers, json=body, extensions=extensions
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    raw = line[6:]
                    if base != ENDPOINTS["anthropic"]:
                        if raw == "[DONE]":
                            done = True
                            circuit(base, key, False, model=payload.get("model", ""))
                        yield raw
                        continue
                    event = json.loads(raw)
                    kind = event["type"]
                    if kind == "error":
                        raise ValueError("Provider stream error")
                    if kind == "message_start":
                        message = event["message"]
                        identifier = message["id"]
                        u = message.get("usage", {})
                        usage["prompt_tokens"] = (
                            u.get("input_tokens", 0)
                            + u.get("cache_creation_input_tokens", 0)
                            + u.get("cache_read_input_tokens", 0)
                        )
                    if (
                        kind == "content_block_delta"
                        and event["delta"]["type"] == "text_delta"
                    ):
                        yield json.dumps(
                            {
                                "id": identifier,
                                "object": "chat.completion.chunk",
                                "created": int(time.time()),
                                "model": payload["model"],
                                "choices": [
                                    {
                                        "index": 0,
                                        "delta": {"content": event["delta"]["text"]},
                                        "finish_reason": None,
                                    }
                                ],
                            }
                        )
                    if kind == "message_delta":
                        usage["completion_tokens"] = event.get("usage", {}).get(
                            "output_tokens", 0
                        )
                    if kind == "message_stop":
                        usage["total_tokens"] = sum(usage.values())
                        yield json.dumps(
                            {
                                "id": identifier,
                                "object": "chat.completion.chunk",
                                "created": int(time.time()),
                                "model": payload["model"],
                                "choices": [],
                                "usage": usage,
                            }
                        )
                        done = True
                        circuit(base, key, False, model=payload.get("model", ""))
                        yield "[DONE]"
        if not done:
            raise ValueError("Truncated provider stream")
    except (TimeoutError, httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        circuit(base, key, True, model=payload.get("model", ""))
        raise ProviderError(
            "Provider stream failed",
            uncertain=not isinstance(
                exc, (httpx.HTTPStatusError, httpx.ConnectError, httpx.ConnectTimeout)
            ),
        ) from exc


async def probe(base, key):
    headers = (
        {"x-api-key": key, "anthropic-version": "2023-06-01"}
        if base == ENDPOINTS["anthropic"]
        else {"Authorization": f"Bearer {key}"}
    )
    try:
        url, headers, extensions = await secure_target(base, "/models", headers)
        async with httpx.AsyncClient(
            verify=_TLS, timeout=5, follow_redirects=False, trust_env=False
        ) as client:
            response = await client.get(url, headers=headers, extensions=extensions)
        return {
            "available": response.is_success,
            "status_code": response.status_code,
            "checked_at": int(time.time()),
            "scope": "model-list endpoint, not inference",
        }
    except (httpx.HTTPError, ProviderError, OSError):
        return {
            "available": False,
            "checked_at": int(time.time()),
            "scope": "model-list endpoint, not inference",
        }
