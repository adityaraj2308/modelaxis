import json
import pytest
from sqlalchemy import select
from app.db import Session
from app.models import Workspace, Token, Credential
from app import providers
from .conftest import account


def send(client, workspace, **kwargs):
    return client.post(
        "/v1/chat/completions",
        headers={"X-Workspace-ID": workspace},
        json={
            "model": "ollama/first",
            "messages": [{"role": "user", "content": "Hello"}],
            **kwargs,
        },
    )


def test_auth_cookie_csrf_and_logout(client, workspace):
    assert client.cookies.get("modelaxis_session").startswith("ms_")
    assert (
        client.post(
            f"/api/workspaces/{workspace}/keys",
            headers={"Origin": "https://evil.example"},
            json={"name": "bad"},
        ).status_code
        == 403
    )
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/me").status_code == 401


def test_keys_are_hashed_scoped_and_revocable(client, workspace, provider):
    key = client.post(f"/api/workspaces/{workspace}/keys", json={"name": "App"}).json()
    with Session() as db:
        assert (
            db.scalar(select(Token).where(Token.id == key["id"])).digest != key["key"]
        )
    headers = {"Authorization": "Bearer " + key["key"]}
    assert client.get("/v1/models", headers=headers).status_code == 200
    other = client.post("/api/workspaces", json={"name": "Other"}).json()["id"]
    assert (
        client.get(f"/api/workspaces/{other}/logs", headers=headers).status_code == 403
    )
    assert (
        client.delete(f"/api/workspaces/{workspace}/keys/{key['id']}").status_code
        == 204
    )
    assert client.get("/v1/models", headers=headers).status_code == 401


@pytest.mark.parametrize(
    "endpoint",
    [
        "overview",
        "logs",
        "keys",
        "team",
        "providers",
        "audit",
        "conversations",
        "datasets",
        "experiments",
    ],
)
def test_tenant_isolation(client, workspace, endpoint):
    account(client, "stranger@example.com")
    assert client.get(f"/api/workspaces/{workspace}/{endpoint}").status_code == 403


def test_member_cannot_admin_or_promote(client, workspace):
    account(client, "member@example.com")
    client.post(
        "/api/auth/login",
        json={"email": "owner@example.com", "password": "correct horse battery"},
    )
    assert (
        client.post(
            f"/api/workspaces/{workspace}/team", json={"email": "member@example.com"}
        ).status_code
        == 201
    )
    client.post(
        "/api/auth/login",
        json={"email": "member@example.com", "password": "correct horse battery"},
    )
    assert client.get(f"/api/workspaces/{workspace}/logs").status_code == 200
    assert (
        client.post(
            f"/api/workspaces/{workspace}/keys", json={"name": "Escalate"}
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/workspaces/{workspace}/budget", json={"budget_micros": 999}
        ).status_code
        == 403
    )


def test_usage_ledger_and_no_prompt_logging(client, workspace, provider):
    assert send(client, workspace).status_code == 200
    logs = client.get(f"/api/workspaces/{workspace}/logs").json()
    assert logs[0]["input_tokens"] == 10
    assert logs[0]["output_tokens"] == 4
    assert "Hello" not in json.dumps(logs)
    assert client.get(f"/api/workspaces/{workspace}/overview").json()["requests"] == 1
    with Session() as db:
        assert db.get(Workspace, workspace).reserved_micros == 0


def test_cache_is_opt_in_exact_and_workspace_scoped(client, workspace, provider):
    assert send(client, workspace, cache=True, temperature=0).status_code == 200
    assert send(client, workspace, cache=True, temperature=0).json()["modelaxis"][
        "cache_hit"
    ]
    other = client.post("/api/workspaces", json={"name": "Other"}).json()["id"]
    assert not send(client, other, cache=True, temperature=0).json()["modelaxis"][
        "cache_hit"
    ]
    send(client, workspace, cache=True, temperature=1)
    assert len(provider) == 3


def test_credential_encryption_and_budget_rejection(client, workspace, provider):
    key = "sk-this-is-a-test-secret"
    assert (
        client.post(
            f"/api/workspaces/{workspace}/providers/openai", json={"key": key}
        ).status_code
        == 204
    )
    with Session() as db:
        assert key not in db.get(Credential, (workspace, "openai")).ciphertext
    assert key not in client.get(f"/api/workspaces/{workspace}/providers").text
    client.patch(f"/api/workspaces/{workspace}/budget", json={"budget_micros": 1})
    assert send(client, workspace, model="openai/test-cloud").status_code == 402
    assert not provider
    client.patch(f"/api/workspaces/{workspace}/budget", json={"budget_micros": 100000})
    assert send(client, workspace, model="openai/test-cloud").status_code == 200
    with Session() as db:
        assert db.get(Workspace, workspace).spent_micros == 18
        assert db.get(Workspace, workspace).reserved_micros == 0


def test_failover_before_response_and_failed_reservation_release(
    client, workspace, monkeypatch
):
    calls = []

    async def complete(base, key, payload):
        calls.append(payload["model"])
        if payload["model"] == "first":
            raise providers.ProviderError()
        return {
            "choices": [{"message": {"content": "Fallback"}}],
            "usage": {"prompt_tokens": 2, "completion_tokens": 1},
        }

    monkeypatch.setattr(providers, "complete", complete)
    assert (
        send(client, workspace, fallback_models=["ollama/second"]).json()["model"]
        == "ollama/second"
    )
    assert calls == ["first", "second"]
    assert send(client, workspace).status_code == 502
    with Session() as db:
        assert db.get(Workspace, workspace).reserved_micros == 0


def test_streaming_and_no_midstream_failover(client, workspace, monkeypatch):
    calls = []

    async def stream(base, key, payload):
        calls.append(payload["model"])
        yield json.dumps({"choices": [{"delta": {"content": "partial"}}]})
        raise providers.ProviderError()

    monkeypatch.setattr(providers, "stream", stream)
    response = send(client, workspace, stream=True, fallback_models=["ollama/second"])
    assert "partial" in response.text and "provider_error" in response.text
    assert "[DONE]" not in response.text
    assert calls == ["first"]
    assert (
        client.get(f"/api/workspaces/{workspace}/logs").json()[0]["status"] == "partial"
    )


def test_stream_success_usage_and_done(client, workspace, monkeypatch):
    async def stream(base, key, payload):
        yield json.dumps({"choices": [{"delta": {"content": "hello"}}]})
        yield json.dumps(
            {"choices": [], "usage": {"prompt_tokens": 5, "completion_tokens": 1}}
        )
        yield "[DONE]"

    monkeypatch.setattr(providers, "stream", stream)
    response = send(client, workspace, stream=True)
    assert response.text.endswith("data: [DONE]\n\n")
    assert (
        client.get(f"/api/workspaces/{workspace}/logs").json()[0]["output_tokens"] == 1
    )


def test_auto_refuses_unmeasured_quality(client, workspace):
    assert send(client, workspace, model="auto").status_code == 422


def test_concurrent_budget_reservations_are_atomic(client, workspace, monkeypatch):
    import asyncio
    from concurrent.futures import ThreadPoolExecutor
    from fastapi.testclient import TestClient
    from app.main import app

    client.post(
        f"/api/workspaces/{workspace}/providers/openai",
        json={"key": "sk-test-concurrency"},
    )
    client.patch(f"/api/workspaces/{workspace}/budget", json={"budget_micros": 1200})
    raw = client.post(
        f"/api/workspaces/{workspace}/keys", json={"name": "Concurrent"}
    ).json()["key"]

    async def slow_complete(base, key, payload):
        await asyncio.sleep(0.4)
        return {
            "choices": [{"message": {"content": "Test"}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 512},
        }

    monkeypatch.setattr(providers, "complete", slow_complete)

    def invoke(_):
        with TestClient(app) as c:
            return c.post(
                "/v1/chat/completions",
                headers={"Authorization": "Bearer " + raw},
                json={
                    "model": "openai/test-cloud",
                    "messages": [{"role": "user", "content": "Hello"}],
                },
            ).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = list(pool.map(invoke, range(4)))
    assert codes.count(200) == 1
    assert codes.count(402) == 3
    with Session() as db:
        w = db.get(Workspace, workspace)
        assert w.spent_micros == 1034 and w.reserved_micros == 0


def test_stream_fallback_before_first_chunk(client, workspace, monkeypatch):
    async def stream(base, key, payload):
        if payload["model"] == "first":
            raise providers.ProviderError()
        yield '{"choices":[{"delta":{"content":"Fallback fixture"}}]}'
        yield "[DONE]"

    monkeypatch.setattr(providers, "stream", stream)
    response = send(client, workspace, stream=True, fallback_models=["ollama/second"])
    assert "Fallback fixture" in response.text and "[DONE]" in response.text


def test_request_validation(client, workspace):
    assert send(client, workspace, max_tokens=-1).status_code == 422
    assert send(client, workspace, model="unknown").status_code == 404
    assert (
        send(
            client, workspace, messages=[{"role": "user", "content": "x" * 32000}] * 3
        ).status_code
        == 413
    )


def test_rate_limit(client, workspace, provider, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings(), "rate_limit", 1)
    assert send(client, workspace).status_code == 200
    assert send(client, workspace).status_code == 429


def test_conversation_isolation_and_deletion(client, workspace):
    row = client.post(
        f"/api/workspaces/{workspace}/conversations",
        json={
            "title": "Private",
            "messages": [{"role": "user", "content": "Private prompt"}],
        },
    ).json()
    other = client.post("/api/workspaces", json={"name": "Other"}).json()["id"]
    client.delete(f"/api/workspaces/{other}/conversations/{row['id']}")
    assert len(client.get(f"/api/workspaces/{workspace}/conversations").json()) == 1
    client.delete(f"/api/workspaces/{workspace}/conversations/{row['id']}")
    assert client.get(f"/api/workspaces/{workspace}/conversations").json() == []


@pytest.mark.parametrize("keys", [[""], ["a", "b"]])
def test_ambiguous_idempotency_rejected(client, workspace, keys):
    response = client.post(
        "/v1/chat/completions",
        headers=[("X-Workspace-ID", workspace)]
        + [("Idempotency-Key", k) for k in keys],
        json={
            "model": "ollama/first",
            "messages": [{"role": "user", "content": "Hello"}],
        },
    )
    assert response.status_code == 400


def test_lossy_semantic_anchors():
    from app.semantic import eligible

    for prompt in [
        "explain operators in c++",
        "explain the meaning of 東京",
        "what is the a an the",
    ]:
        assert not eligible([{"role": "user", "content": prompt}], "public")


def test_unknown_stream_outcome_does_not_double_dispatch(
    client, workspace, monkeypatch
):
    calls = []

    async def interrupted(base, key, payload):
        calls.append(payload["model"])
        raise providers.ProviderError("read timeout", uncertain=True)
        yield

    monkeypatch.setattr(providers, "stream", interrupted)
    response = send(client, workspace, stream=True, fallback_models=["ollama/second"])
    assert "fallback suppressed" in response.text
    assert calls == ["first"]
    assert (
        client.get(f"/api/workspaces/{workspace}/logs").json()[0]["status"]
        == "uncertain"
    )
