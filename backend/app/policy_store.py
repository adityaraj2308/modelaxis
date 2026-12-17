"""Operator-pinned policy. A missing or rejected configured policy must never silently downgrade."""

import json, re
from functools import lru_cache
from pathlib import Path
import httpx
from fastapi import HTTPException
from sqlalchemy import select
from . import quality, providers, semantic
from .config import settings
from .models import Credential, Workspace


@lru_cache(maxsize=2)
def active(version):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,60}", version):
        raise ValueError("Invalid version")
    path = Path("/run/modelaxis-policies") / version
    raw = path.with_suffix(".json")
    if raw.stat().st_size > 8000000:
        raise ValueError("Oversized policy")
    p = quality.load(
        raw.read_bytes(),
        path.with_suffix(".mac").read_text().strip(),
        settings().quality_key.encode(),
        version,
    )
    if (
        not 0 <= p["threshold"] <= 1
        or not 0 <= p["ood_min"] <= 1
        or len(p["models"]) > 256
    ):
        raise ValueError("Invalid policy constraints")
    return p


def status():
    version = settings().quality_version
    if not version:
        from .guarded import status as guarded_status

        return guarded_status()
    try:
        p = active(version)
        return [
            dict(
                version=version,
                model=k,
                state="Approved" if v["qualified"] else "Excluded",
                samples=v["calibration_n"],
                median_ms=round(v["median_ms"]),
            )
            for k, v in p["models"].items()
        ]
    except (OSError, KeyError, ValueError, TypeError):
        return [dict(version=version, state="Unavailable", model="Requests refused")]


async def select_policy(db, wid, models, body, prefs, bound):
    cfg = settings()
    try:
        p = active(cfg.quality_version)
        async with httpx.AsyncClient(timeout=4, trust_env=False) as client:
            r = await client.get(cfg.ollama_url.removesuffix("/v1") + "/api/tags")
            r.raise_for_status()
            versions = {"ollama/" + m["name"]: m["digest"] for m in r.json()["models"]}
        enc = cfg.embedding_model
        if (
            versions.get("ollama/" + enc + ("" if ":" in enc else ":latest"))
            != p["encoder"]
        ):
            raise ValueError("Encoder version mismatch")
        for name, rev in json.loads(cfg.quality_provider_versions).items():
            if name in models and not models[name].local:
                versions[name] = rev
        keys = set(
            db.scalars(
                select(Credential.provider).where(Credential.workspace_id == wid)
            )
        )
        ws = db.get(Workspace, wid)
        budget = max(0, ws.budget_micros - ws.spent_micros - ws.reserved_micros)
        pool = quality.eligible(
            p,
            models,
            versions,
            keys,
            set(models),
            body.privacy == "private" or prefs.get("local_only", False),
            body.stream,
            bound,
            min(budget, prefs.get("max_cost_micros", 1e9)),
            prefs.get("max_latency_ms", 120000),
        )
        for name in list(pool):
            try:
                providers.circuit(
                    *providers.connection(models[name], wid, db),
                    model=models[name].name,
                )
            except providers.ProviderError:
                pool.pop(name)
        if not pool:
            raise HTTPException(422, "No qualified model meets current constraints")
        msgs = [m.model_dump() for m in body.messages]
        db.rollback()
        vec = await semantic.embed(
            "\n".join(m["role"] + ": " + m["content"] for m in msgs)
        )
        decision = quality.choose(
            p, msgs, vec, pool, body.preference or prefs.get("policy", "balanced")
        )
        if not decision["order"]:
            raise HTTPException(
                422, "Insufficient evidence for this request. Select a manual model."
            )
        decision["probabilities"] = {
            m: v for m, v in decision["probabilities"].items() if m in pool
        }
        decision["order"] = decision["order"][:2]
        return decision
    except (
        ValueError,
        KeyError,
        OSError,
        TypeError,
        httpx.HTTPError,
        OverflowError,
        IndexError,
    ) as exc:
        raise HTTPException(503, "Routing policy unavailable") from exc
