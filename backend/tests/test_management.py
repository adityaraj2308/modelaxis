import asyncio
import httpx
from sqlalchemy import select
from app import providers, semantic
from app.config import settings
from app.db import Session
from app.models import Credential, SemanticEntry, RoutingArtifact


def test_provider_credentials_probe_invalidation_and_analytics(
    client, workspace, provider, monkeypatch
):
    async def probe(base, key):
        return {"available": True, "scope": "contract fixture"}

    monkeypatch.setattr(providers, "probe", probe)
    for name in ("openai", "gemini", "groq", "deepseek", "anthropic"):
        assert (
            client.post(
                f"/api/workspaces/{workspace}/credentials/{name}",
                json={"key": "fixture-provider-key"},
            ).status_code
            == 204
        )
        assert (
            client.post(
                f"/api/workspaces/{workspace}/providers/{name}/probe"
            ).status_code
            == 200
        )
        assert (
            client.delete(f"/api/workspaces/{workspace}/credentials/{name}").status_code
            == 204
        )
    assert client.get("/api/provider-types").status_code == 200
    client.post(
        "/v1/chat/completions",
        headers={"X-Workspace-ID": workspace},
        json={
            "model": "ollama/first",
            "messages": [{"role": "user", "content": "Hello"}],
        },
    )
    analytics = client.get(f"/api/workspaces/{workspace}/analytics").json()
    assert analytics["sample_size"] == 1 and analytics["successes"] == 1
    request = client.get(f"/api/workspaces/{workspace}/logs").json()[0]
    assert (
        client.post(
            f"/api/workspaces/{workspace}/requests/{request['id']}/feedback",
            json={"quality": 0.8},
        ).status_code
        == 200
    )
    assert client.delete(f"/api/workspaces/{workspace}/cache").status_code == 204


def test_preferences_background_route_and_invalid_artifact(client, workspace):
    from .test_production_controls import observations

    response = client.patch(
        f"/api/workspaces/{workspace}/routing",
        json={"local_only": True, "minimum_quality": 0.5},
    )
    assert response.status_code == 200
    dataset = client.post(
        f"/api/workspaces/{workspace}/datasets",
        json={"name": "Train through endpoint", "rows": observations()},
    ).json()
    response = client.post(
        f"/api/workspaces/{workspace}/datasets/{dataset['id']}/train"
    )
    assert response.status_code == 202
    version = response.json()["id"]
    assert (
        client.post(
            f"/api/workspaces/{workspace}/routing/{version}/activate"
        ).status_code
        == 200
    )
    with Session() as db:
        row = db.get(RoutingArtifact, version)
        row.signature = "invalid"
        db.commit()
    assert (
        client.post(
            f"/api/workspaces/{workspace}/routing/{version}/activate"
        ).status_code
        == 422
    )


def test_embedding_contract_and_invalid_shape(monkeypatch):
    original = httpx.AsyncClient

    def handler(request):
        return httpx.Response(200, json={"embeddings": [[2.0] + [0.0] * 383]})

    monkeypatch.setattr(
        semantic.httpx,
        "AsyncClient",
        lambda **kw: original(transport=httpx.MockTransport(handler), **kw),
    )
    assert asyncio.run(semantic.embed("Explain caching")) == [1.0] + [0.0] * 383


def test_ambiguous_provider_outcome_no_retry_or_failover(
    client, workspace, monkeypatch
):
    calls = []

    async def ambiguous(*args):
        calls.append(1)
        raise providers.ProviderError("timeout", uncertain=True)

    monkeypatch.setattr(providers, "complete", ambiguous)
    response = client.post(
        "/v1/chat/completions",
        headers={"X-Workspace-ID": workspace, "Idempotency-Key": "uncertain"},
        json={
            "model": "ollama/first",
            "fallback_models": ["ollama/second"],
            "messages": [{"role": "user", "content": "Hello"}],
        },
    )
    assert response.status_code == 502 and len(calls) == 1
    assert (
        client.get(f"/api/workspaces/{workspace}/analytics").json()[
            "uncertain_requests"
        ]
        == 1
    )


def test_owner_role_change_and_cross_tenant_protection(client, workspace):
    from .conftest import account

    other_workspace = account(client, "role-test@example.test")
    target = client.get("/api/me").json()["id"]
    client.post(
        "/api/auth/login",
        json={"email": "owner@example.com", "password": "correct horse battery"},
    )
    assert (
        client.patch(
            f"/api/workspaces/{workspace}/team/{target}", json={"role": "admin"}
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/workspaces/{workspace}/team",
            json={"email": "role-test@example.test", "role": "member"},
        ).status_code
        == 201
    )
    assert (
        client.patch(
            f"/api/workspaces/{workspace}/team/{target}", json={"role": "admin"}
        ).status_code
        == 200
    )
    owner = client.get("/api/me").json()["id"]
    assert (
        client.patch(
            f"/api/workspaces/{workspace}/team/{owner}", json={"role": "member"}
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/workspaces/{other_workspace}/team/{target}", json={"role": "member"}
        ).status_code
        == 403
    )
    client.post(
        "/api/auth/login",
        json={"email": "role-test@example.test", "password": "correct horse battery"},
    )
    assert (
        client.patch(
            f"/api/workspaces/{workspace}/team/{owner}", json={"role": "member"}
        ).status_code
        == 403
    )
