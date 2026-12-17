import json
import pytest
from app import guarded, providers, decision
from app.instructions import binary_request, choose_reviewed

LABEL = [dict(role="user", content="Choose red or green. Only the label. Grass.")]


def profile(n=98, ms=100):
    return dict(
        tasks={"general": [n, 100], "binary": [n, 100]},
        qualified=True,
        digest="pin",
        median_ms=ms,
        p95_ms=ms + 10,
        binary_ms=[ms, ms + 10],
        context=2048,
    )


def test_evidence_margin():
    reg = {
        "best": profile(),
        "fast": profile(97, 5),
        "cheap": profile(96, 80),
        "bad": profile(70, 1),
    }
    costs = dict(best=100, fast=50, cheap=1, bad=0)
    for pref, expected in (
        ("quality", "best"),
        ("latency", "fast"),
        ("cost", "cheap"),
        ("balanced", "best"),
    ):
        d = choose_reviewed(LABEL, reg, costs, pref)
        assert d["order"][0] == expected
        assert "bad" not in d["order"]
    with pytest.raises(ValueError):
        decision.rank(LABEL, reg, {"bad": 0})
    assert not binary_request([*LABEL, *LABEL])
    for text in (
        "Explain why red or green is used.",
        "Output JSON only: red or green",
        "An update commits or rolls back. Give the property name only.",
    ):
        assert not binary_request([dict(role="user", content=text)])


@pytest.fixture
def routed(monkeypatch, client, workspace):
    async def pins(models):
        return {"ollama/first": "pin", "ollama/second": "pin"}

    monkeypatch.setattr(guarded, "available", pins)
    monkeypatch.setattr(guarded, "BINARY_ENABLED", True)
    monkeypatch.setattr(
        guarded,
        "PROFILES",
        {"ollama/first": profile(), "ollama/second": profile(97, 10)},
    )

    def ask(**opts):
        body = dict(model="smart", messages=LABEL, temperature=0)
        return client.post(
            "/v1/chat/completions",
            headers={"X-Workspace-ID": workspace},
            json={**body, **opts},
        )

    return ask


def test_preferences_and_admission(routed, provider):
    assert routed(preference="quality").json()["model"] == "ollama/first"
    assert routed(preference="latency").json()["model"] == "ollama/second"
    assert routed(max_tokens=2048).status_code == 422
    assert routed(minimum_quality=0.9).status_code == 422
    for r in guarded.PROFILES.values():
        r["digest"] = "rotated"
    assert routed().status_code == 422
    assert len(provider) == 2


def test_safe_failover(routed, monkeypatch, provider):
    original = providers.complete

    async def fail(base, key, payload):
        if payload["model"] == "first":
            raise providers.ProviderError("offline", uncertain=False)
        return await original(base, key, payload)

    monkeypatch.setattr(providers, "complete", fail)
    response = routed().json()
    detail = json.loads(response["modelaxis"]["explanation"])
    assert detail["selected"] == response["model"] == "ollama/second"
    assert detail["fallback_from"] == "ollama/first"


def test_unknown_outcome(routed, monkeypatch):
    calls = []

    async def fail(base, key, payload):
        calls.append(payload["model"])
        raise providers.ProviderError("interrupted", uncertain=True)

    monkeypatch.setattr(providers, "complete", fail)
    assert routed().status_code == 502 and len(calls) == 1


def test_started_stream(routed, monkeypatch):
    calls = []

    async def stream(base, key, payload):
        calls.append(payload["model"])
        yield json.dumps({"choices": [{"delta": {"content": "first fragment"}}]})
        raise providers.ProviderError("lost", uncertain=True)

    monkeypatch.setattr(providers, "stream", stream)
    response = routed(stream=True)
    assert "first fragment" in response.text and len(calls) == 1
    assert "provider_error" in response.text

def test_unavailable_manifest(routed,monkeypatch,provider):
    async def offline(models):
        return {"": "local-unavailable"}
    monkeypatch.setattr(guarded,"available",offline)
    assert routed().status_code==503
    assert not provider
