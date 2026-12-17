import hashlib, hmac, json
import pytest
from app import quality, policy_store
from app.providers import Model
from app.config import settings


def sample():
    return dict(
        schema=1,
        version="contract",
        floor=0.7,
        threshold=0.7,
        method="constant",
        examples=[[1] + [0] * 396],
        ood_min=0.1,
        encoder="local-fixture",
        evaluation=dict(advantage=True, accuracy=0.95, coverage=0.85, n=100),
        models={
            name: dict(
                qualified=True,
                prior=prob,
                calibration=[1, 0],
                context=2048,
                median_ms=10,
                p95_ms=100,
                digest="v1",
            )
            for name, prob in [
                ("ollama/first", 0.9),
                ("ollama/second", 0.8),
                ("openai/a", 0.99),
                ("gemini/b", 0.45),
                ("anthropic/c", 0.5),
            ]
        },
    )


def test_contract_integrity():
    key = b"x" * 32
    p = sample()

    def verify(p, version="contract", extra=b""):
        b = json.dumps(p).encode()
        return quality.load(
            b + extra, hmac.digest(key, b, "sha256").hex(), key, version
        )

    assert verify(p) == p
    with pytest.raises(ValueError):
        verify(p, extra=b" ")
    with pytest.raises(ValueError):
        verify(p, "stale")
    for field, value in [
        ("accuracy", 0.9),
        ("coverage", 0.79),
        ("advantage", False),
        ("n", 2),
    ]:
        with pytest.raises(ValueError):
            verify({**p, "evaluation": {**p["evaluation"], field: value}})


def test_registry_and_risk():
    policy = sample()
    models = {
        name: Model(name, *name.split("/"), local=name.startswith("ollama/"))
        for name in policy["models"]
    }
    versions = dict.fromkeys(models, "v1")

    def pool(**changes):
        opts = dict(
            models=models,
            versions=versions,
            credentialed={"openai", "anthropic", "gemini"},
            healthy=set(models),
            private=False,
            stream=True,
            context=512,
            budget=1000,
            latency=200,
        )
        return quality.eligible(policy, **{**opts, **changes})

    assert len(pool()) == 5
    assert len(pool(private=True)) == len(pool(credentialed=set())) == 2
    assert not pool(context=4096) and not pool(healthy=set()) and not pool(latency=99)
    models["openai/a"].input_micros = 10
    assert "openai/a" not in pool()
    models["openai/a"].input_micros = 0
    assert "openai/a" not in pool(versions={**versions, "openai/a": "changed"})
    policy["models"]["gemini/b"]["qualified"] = False
    assert "gemini/b" not in pool()
    models["anthropic/c"].capabilities = ["text"]
    assert "anthropic/c" not in pool()
    msgs = [dict(role="user", content="hello")]
    decision = quality.choose(policy, msgs, [1] + [0] * 383, pool())
    assert decision["order"] == ["openai/a", "ollama/first", "ollama/second"]
    assert not quality.choose(policy, msgs, [-1] + [0] * 383, pool())["order"]
    with pytest.raises(ValueError):
        quality.choose(policy, msgs, [float("nan")] * 384, pool())


def test_policy_failure_and_tools(client, workspace, monkeypatch):
    monkeypatch.setattr(settings(), "quality_version", "missing")

    def ask(t):
        return client.post(
            "/v1/chat/completions",
            headers={"X-Workspace-ID": workspace},
            json=dict(
                model="smart", temperature=0, messages=[dict(role="user", content=t)]
            ),
        )

    assert ask("Hello there").status_code == 503
    assert ask("Compute 125 * 9.").json()["model"] == "modelaxis/exact"


def test_gateway_registry_branch(client, workspace, monkeypatch, provider):
    monkeypatch.setattr(settings(), "quality_version", "contract")

    async def select(*args):
        return dict(order=["ollama/second"], version="contract")

    monkeypatch.setattr(policy_store, "select_policy", select)
    r = client.post(
        "/v1/chat/completions",
        headers={"X-Workspace-ID": workspace},
        json=dict(
            model="smart", temperature=0, messages=[dict(role="user", content="hi")]
        ),
    )
    assert r.status_code == 200 and r.json()["model"] == "ollama/second"
    assert "contract" in r.json()["modelaxis"]["explanation"]
