import asyncio
import copy
from datetime import timedelta
import json
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from app import intelligence, ledger, providers, semantic
from app.config import settings
from app.db import Session, now
from app.models import Workspace, Reservation, User, Dataset, RoutingArtifact
from .conftest import account


def observations():
    prompts = [
        "Explain ocean tides",
        "Classify positive sentiment",
        "Calculate the area of a triangle",
        "Debug a Python loop",
        "Extract the invoice fields",
        "Summarize this novel",
        "Name three European capitals",
        "Order these logical propositions",
        "Return valid JSON",
        "Describe cellular respiration",
        "Translate a greeting",
        "Compare merge sort complexity",
        "Explain database indexing",
        "Identify a musical instrument",
        "Define photosynthesis",
    ]
    return [
        dict(
            prompt=p,
            model=m,
            quality=0.95 if m.endswith("first") else 0.8,
            cost_micros=0,
            latency_ms=100 if m.endswith("first") else 50,
            group_id=f"family-{i}",
        )
        for i, p in enumerate(prompts)
        for m in ("ollama/first", "ollama/second")
    ]


def test_training_group_split_and_no_fit_during_prediction(monkeypatch):
    rows = observations()
    parts = intelligence.split_rows(rows)
    groups = [{r["group_id"] for r in v} for v in parts.values()]
    assert (
        not groups[0] & groups[1]
        and not groups[0] & groups[2]
        and not groups[1] & groups[2]
    )
    payload, metadata = intelligence.train(rows)
    assert set(metadata["test"]) == {
        "adaptive",
        "random",
        "cheap",
        "fast",
        "quality",
        "rule",
    }
    monkeypatch.setattr(
        intelligence.Ridge,
        "fit",
        lambda *a, **kw: pytest.fail("Online fitting is forbidden"),
    )
    chosen, details = intelligence.select_model(
        payload, "Explain indexing", minimum=0.5
    )
    assert chosen.startswith("ollama/") and len(details["candidates"]) == 2
    with pytest.raises(ValueError):
        intelligence.select_model(
            payload, "Explain indexing", preferences={"max_latency_ms": 0}
        )


def test_artifact_tampering_and_unsafe_values_rejected():
    payload, _ = intelligence.train(observations())
    signature = intelligence.sign(payload)
    intelligence.validate(payload, signature)
    changed = copy.deepcopy(payload)
    changed["models"]["ollama/first"]["intercept"][0] = 1
    with pytest.raises(ValueError):
        intelligence.validate(changed, signature)
    changed["models"]["ollama/first"]["quality_margin"] = -1
    with pytest.raises(ValueError):
        intelligence.validate(changed, intelligence.sign(changed))
    changed["models"]["ollama/first"]["coefficients"] = [[1]]
    with pytest.raises(ValueError):
        intelligence.validate(changed, intelligence.sign(changed))


def test_background_training_activation_rollback_and_tenant_scope(client, workspace):
    dataset = client.post(
        f"/api/workspaces/{workspace}/datasets",
        json={"name": "Contract dataset", "rows": observations()},
    ).json()
    versions = []
    # Execute the worker entry point directly; the PostgreSQL/Redis suite also tests queue delivery separately.
    from app.workers import train_router

    with Session() as db:
        for _ in range(2):
            artifact = RoutingArtifact(workspace_id=workspace, dataset_id=dataset["id"])
            db.add(artifact)
            db.commit()
            versions.append(artifact.id)
            train_router.run(artifact.id)
    for version in [*versions, versions[0]]:
        assert (
            client.post(
                f"/api/workspaces/{workspace}/routing/{version}/activate"
            ).status_code
            == 200
        )
    assert (
        client.get(f"/api/workspaces/{workspace}/routing").json()["active_version"]
        == versions[0]
    )
    assert (
        client.post(
            f"/api/workspaces/{workspace}/routing/preview",
            json={"prompt": "Explain indexing"},
        ).status_code
        == 200
    )
    other = client.post("/api/workspaces", json={"name": "Other"}).json()["id"]
    assert (
        client.post(
            f"/api/workspaces/{other}/routing/{versions[0]}/activate"
        ).status_code
        == 404
    )


def test_idempotency_replay_conflict_and_cache_bypass(client, workspace, provider):
    body = {
        "model": "ollama/first",
        "messages": [{"role": "user", "content": "Explain caching"}],
        "cache": True,
        "temperature": 0,
    }
    headers = {"X-Workspace-ID": workspace, "Idempotency-Key": "same-request"}
    first = client.post("/v1/chat/completions", headers=headers, json=body)
    second = client.post("/v1/chat/completions", headers=headers, json=body)
    assert (
        first.status_code == 200
        and first.json() == second.json()
        and len(provider) == 1
    )
    body["max_tokens"] = 2
    assert (
        client.post("/v1/chat/completions", headers=headers, json=body).status_code
        == 409
    )


def test_crash_reconciliation_is_once_and_fail_closed(client, workspace):
    with Session() as db:
        row = ledger.reserve(db, workspace, "principal", "crash", "hash", 100)
        row.expires_at = now() - timedelta(seconds=1)
        db.commit()
        assert ledger.reconcile(db) == 1 and ledger.reconcile(db) == 0
        db.expire_all()
        w = db.get(Workspace, workspace)
        assert w.reserved_micros == 0 and w.spent_micros == 100
        assert not ledger.settle(db, row.id, 20)
        with pytest.raises(HTTPException):
            ledger.reserve(db, workspace, "principal", "crash", "hash", 100)


@pytest.mark.parametrize(
    "prompt",
    [
        "What is my password?",
        "Explain caching without encryption",
        "Explain caching for 12 users",
        "Explain caching in Paris",
        "What is the latest news?",
        'Explain "shared" caching',
    ],
)
def test_unsafe_semantic_requests_bypass(prompt):
    assert not semantic.eligible([{"role": "user", "content": prompt}], "public")


def test_semantic_scopes_configuration_content_and_expiry(client, workspace):
    vector = [1.0] + [0.0] * 383
    with Session() as db:
        semantic.save(
            db,
            workspace,
            "user-a",
            "config",
            "Explain database caching",
            vector,
            {"answer": "cached"},
        )
        db.commit()
        assert semantic.find(
            db, workspace, "user-a", "config", "Please explain database caching", vector
        )
        assert not semantic.find(
            db, workspace, "user-b", "config", "Explain database caching", vector
        )
        assert not semantic.find(
            db, "other", "user-a", "config", "Explain database caching", vector
        )
        assert not semantic.find(
            db, workspace, "user-a", "changed", "Explain database caching", vector
        )
        assert not semantic.find(
            db, workspace, "user-a", "config", "Explain database encryption", vector
        )
        entry = semantic.find(
            db, workspace, "user-a", "config", "Explain database caching", vector
        )
        entry.expires_at = now() - timedelta(seconds=1)
        db.commit()
        assert not semantic.find(
            db, workspace, "user-a", "config", "Explain database caching", vector
        )


def test_semantic_gateway_hit_and_private_bypass(
    client, workspace, provider, monkeypatch
):
    async def embed(text):
        return [1.0] + [0.0] * 383

    monkeypatch.setattr(semantic, "embed", embed)
    body = {
        "model": "ollama/first",
        "messages": [{"role": "user", "content": "Explain database caching"}],
        "semantic_cache": True,
        "privacy": "public",
        "temperature": 0,
    }
    headers = {"X-Workspace-ID": workspace}
    assert (
        client.post("/v1/chat/completions", headers=headers, json=body).status_code
        == 200
    )
    body["messages"][0]["content"] = "Please explain database caching"
    assert (
        client.post("/v1/chat/completions", headers=headers, json=body).json()[
            "modelaxis"
        ]["cache_type"]
        == "semantic"
    )
    body["privacy"] = "private"
    assert not client.post("/v1/chat/completions", headers=headers, json=body).json()[
        "modelaxis"
    ]["cache_hit"]
    assert len(provider) == 2


def test_admin_body_limit_correlation_and_metrics(client, workspace, monkeypatch):
    assert client.get("/api/admin").status_code == 403
    with Session() as db:
        user = db.scalar(select(User))
        assert user.is_admin is False
        user.is_admin = True
        db.commit()
    assert client.get("/api/admin").status_code == 200
    response = client.get("/health/live")
    assert response.status_code == 200 and response.headers["x-correlation-id"]
    monkeypatch.setattr(settings(), "max_body_bytes", 20)
    assert client.post("/api/auth/login", content="x" * 21).status_code == 413
    monkeypatch.setattr(settings(), "metrics_token", "metrics-test")
    assert client.get("/metrics").status_code == 401
    assert (
        "modelaxis"
        in client.get("/metrics", headers={"Authorization": "Bearer metrics-test"}).text
    )


@pytest.mark.parametrize("endpoint", ["routing", "analytics", "billing"])
def test_new_management_tenant_isolation(client, workspace, endpoint):
    account(client, "different@example.com")
    assert client.get(f"/api/workspaces/{workspace}/{endpoint}").status_code == 403
