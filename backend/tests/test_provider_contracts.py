"""HTTP contract fixtures, NOT evidence of successful cloud inference."""

import asyncio
import json
import socket
import httpx
import pytest
from app import providers
from app.config import settings


@pytest.fixture(autouse=True)
def clean_circuits(monkeypatch):
    monkeypatch.setattr(settings(), "redis_url", "")
    providers._circuits.clear()


def transport(monkeypatch, handler):
    original = httpx.AsyncClient
    monkeypatch.setattr(
        providers.httpx,
        "AsyncClient",
        lambda **kw: original(transport=httpx.MockTransport(handler), **kw),
    )


PAYLOAD = {
    "model": "fixture-model",
    "messages": [
        {"role": "system", "content": "Be concise"},
        {"role": "user", "content": "Hello"},
    ],
    "max_tokens": 32,
    "temperature": 0,
}


@pytest.mark.parametrize(
    "provider", ["openai", "gemini", "groq", "deepseek", "ollama", "custom"]
)
def test_compatible_request_response_and_sse(provider, monkeypatch):
    base = providers.ENDPOINTS.get(provider, "http://localhost:11434/v1")

    def handler(request):
        body = json.loads(request.content)
        assert request.headers["authorization"] == "Bearer fixture-key"
        assert (
            request.url.path.endswith("/chat/completions")
            and body["messages"] == PAYLOAD["messages"]
        )
        if body["stream"]:
            assert body["stream_options"]["include_usage"]
            return httpx.Response(
                200,
                text='data: {"choices":[{"delta":{"content":"Hi"}}]}\n\ndata: {"choices":[],"usage":{"prompt_tokens":2,"completion_tokens":1}}\n\ndata: [DONE]\n\n',
            )
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "Hi"}}],
                "usage": {"prompt_tokens": 2, "completion_tokens": 1},
            },
        )

    transport(monkeypatch, handler)
    assert (
        asyncio.run(providers.complete(base, "fixture-key", PAYLOAD))["usage"][
            "prompt_tokens"
        ]
        == 2
    )

    async def collect():
        return [item async for item in providers.stream(base, "fixture-key", PAYLOAD)]

    assert asyncio.run(collect())[-1] == "[DONE]"


def test_anthropic_translation_stream_and_usage(monkeypatch):
    def handler(request):
        body = json.loads(request.content)
        assert body["system"] == "Be concise" and len(body["messages"]) == 1
        assert request.headers["x-api-key"] == "fixture-key"
        if body["stream"]:
            events = [
                {
                    "type": "message_start",
                    "message": {
                        "id": "test",
                        "usage": {"input_tokens": 3, "cache_read_input_tokens": 2},
                    },
                },
                {
                    "type": "content_block_delta",
                    "delta": {"type": "text_delta", "text": "Hi"},
                },
                {"type": "message_delta", "usage": {"output_tokens": 1}},
                {"type": "message_stop"},
            ]
            return httpx.Response(
                200, text="".join("data: " + json.dumps(e) + "\n\n" for e in events)
            )
        return httpx.Response(
            200,
            json={
                "id": "test",
                "model": "fixture-model",
                "content": [{"type": "text", "text": "Hi"}],
                "usage": {
                    "input_tokens": 3,
                    "output_tokens": 1,
                    "cache_read_input_tokens": 2,
                },
                "stop_reason": "end_turn",
            },
        )

    transport(monkeypatch, handler)
    result = asyncio.run(
        providers.complete(providers.ENDPOINTS["anthropic"], "fixture-key", PAYLOAD)
    )
    assert result["usage"]["total_tokens"] == 6

    async def collect():
        return [
            i
            async for i in providers.stream(
                providers.ENDPOINTS["anthropic"], "fixture-key", PAYLOAD
            )
        ]

    chunks = asyncio.run(collect())
    assert (
        chunks[-1] == "[DONE]" and json.loads(chunks[-2])["usage"]["total_tokens"] == 6
    )


def test_rate_limit_retry_timeout_and_circuit(monkeypatch):
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(429, json={"error": "rate limit"})

    transport(monkeypatch, handler)
    for _ in range(3):
        with pytest.raises(providers.ProviderError):
            asyncio.run(providers.complete("https://api.openai.com/v1", "key", PAYLOAD))
    assert len(calls) == 9
    with pytest.raises(providers.ProviderError, match="circuit"):
        asyncio.run(providers.complete("https://api.openai.com/v1", "key", PAYLOAD))
    assert len(calls) == 9


@pytest.mark.parametrize(
    "ip", ["127.0.0.1", "10.0.0.1", "169.254.169.254", "::1", "192.168.1.1"]
)
def test_custom_endpoint_ssrf_rejected(monkeypatch, ip):
    monkeypatch.setattr(
        settings(),
        "custom_provider_endpoints",
        json.dumps({"custom": "https://models.example/v1"}),
    )
    monkeypatch.setattr(settings(), "custom_provider_hosts", "models.example")
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a: [(2, 1, 6, "", (ip, 443))])
    with pytest.raises(providers.ProviderError, match="non-public"):
        asyncio.run(
            providers.secure_target(
                "https://models.example/v1", "/chat/completions", {}
            )
        )


def test_custom_public_dns_pinning(monkeypatch):
    monkeypatch.setattr(
        settings(),
        "custom_provider_endpoints",
        json.dumps({"custom": "https://models.example/v1"}),
    )
    monkeypatch.setattr(settings(), "custom_provider_hosts", "models.example")
    monkeypatch.setattr(
        socket, "getaddrinfo", lambda *a: [(2, 1, 6, "", ("8.8.8.8", 443))]
    )
    url, headers, extensions = asyncio.run(
        providers.secure_target("https://models.example/v1", "/chat/completions", {})
    )
    assert (
        url == "https://8.8.8.8/v1/chat/completions"
        and headers["Host"] == "models.example"
        and extensions["sni_hostname"] == "models.example"
    )


def test_truncated_stream_and_timeout_not_retried(monkeypatch):
    calls = []

    def handler(request):
        calls.append(1)
        if json.loads(request.content)["stream"]:
            return httpx.Response(200, text='data: {"choices":[]}\n\n')
        raise httpx.ReadTimeout("ambiguous outcome")

    transport(monkeypatch, handler)
    with pytest.raises(providers.ProviderError):
        asyncio.run(providers.complete("http://localhost:11434/v1", "key", PAYLOAD))
    assert len(calls) == 1

    async def collect():
        return [
            i
            async for i in providers.stream("http://localhost:11434/v1", "key", PAYLOAD)
        ]

    with pytest.raises(providers.ProviderError):
        asyncio.run(collect())


def test_circuit_model_isolation():
    for _ in range(settings().circuit_failures):
        providers.circuit("local", "key", True, model="a")
    with pytest.raises(providers.ProviderError):
        providers.circuit("local", "key", model="a")
    providers.circuit("local", "key", model="b")


def test_circuit_store_loss_after_dispatch_does_not_retry(monkeypatch):
    import redis

    class Broken:
        def delete(self, *args):
            raise redis.RedisError()

        def get(self, *args):
            return None

        def eval(self, *args):
            raise redis.RedisError()

    monkeypatch.setattr(settings(), "redis_url", "redis://localhost")
    monkeypatch.setattr(redis.Redis, "from_url", lambda *a, **kw: Broken())
    transport(
        monkeypatch,
        lambda request: httpx.Response(
            200, json={"choices": [{"message": {"content": "ok"}}]}
        ),
    )
    assert asyncio.run(providers.complete("https://api.openai.com/v1", "key", PAYLOAD))[
        "choices"
    ]
    transport_timeout = httpx.MockTransport(
        lambda request: (_ for _ in ()).throw(httpx.ReadTimeout("timeout"))
    )
    from httpx._client import AsyncClient

    monkeypatch.setattr(
        providers.httpx,
        "AsyncClient",
        lambda **kw: AsyncClient(transport=transport_timeout, **kw),
    )
    with pytest.raises(providers.ProviderError) as caught:
        asyncio.run(providers.complete("https://api.openai.com/v1", "key", PAYLOAD))
    assert caught.value.uncertain
