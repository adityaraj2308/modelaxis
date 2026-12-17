import httpx
import pytest
from app import providers


def transport(monkeypatch, handler):
    original = httpx.AsyncClient
    monkeypatch.setattr(
        providers.httpx,
        "AsyncClient",
        lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs),
    )


async def test_http_adapter_maps_upstream_failure(monkeypatch):
    transport(
        monkeypatch, lambda request: httpx.Response(429, json={"error": "Rate limited"})
    )
    with pytest.raises(providers.ProviderError):
        await providers.complete(
            "https://provider.test/v1", "secret", {"model": "test"}
        )


async def test_http_adapter_validates_response(monkeypatch):
    transport(
        monkeypatch, lambda request: httpx.Response(200, json={"unexpected": True})
    )
    with pytest.raises(providers.ProviderError):
        await providers.complete(
            "https://provider.test/v1", "secret", {"model": "test"}
        )


async def test_http_adapter_authorization_and_stream(monkeypatch):
    def handler(request):
        assert request.headers["authorization"] == "Bearer secret"
        assert request.url.path == "/v1/chat/completions"
        return httpx.Response(
            200, text=': keepalive\n\ndata: {"choices":[]}\n\ndata: [DONE]\n\n'
        )

    transport(monkeypatch, handler)
    chunks = [
        chunk
        async for chunk in providers.stream("https://provider.test/v1", "secret", {})
    ]
    assert chunks == ['{"choices":[]}', "[DONE]"]


async def test_http_adapter_complete(monkeypatch):
    transport(
        monkeypatch,
        lambda request: httpx.Response(
            200, json={"choices": [{"message": {"content": "Fixture"}}]}
        ),
    )
    assert (await providers.complete("https://provider.test/v1", "secret", {}))[
        "choices"
    ][0]["message"]["content"] == "Fixture"
