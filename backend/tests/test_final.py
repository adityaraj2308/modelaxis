from .conftest import account
from app.semantic import anchors


def test_ambiguous_principal(client):
    account(client)
    for headers in [
        [("Authorization", "Basic invalid")],
        [("Authorization", "Bearer invalid"), ("Authorization", "Bearer duplicate")],
    ]:
        assert client.get("/v1/models", headers=headers).status_code in (400, 401)


def test_anchor_integrity():
    assert anchors("Explain red to blue") != anchors("Explain blue to red")
    assert anchors("Explain red to blue") != anchors("Explain red from blue")
    assert anchors("Explain red to blue") != anchors("Explain red to Blue")
    assert anchors("Explain red to blue") == anchors("Please explain red to blue")


def test_policy_gates(monkeypatch):
    from app import intelligence as engine
    import pytest

    def predict(*args):
        return [
            dict(model=m, quality=q, quality_lower=q, latency_ms=t, cost_micros=0)
            for m, q, t in [("A", 0.69, 1), ("B", 0.75, 2), ("C", 0.95, 9)]
        ]

    monkeypatch.setattr(engine, "predict", predict)

    def choose(policy, limits=None):
        return engine.select_model(
            {"task_version": 4}, "hello", preferences={"policy": policy}, limits=limits
        )[0]

    assert choose("latency") == "B"
    assert choose("quality") == "C"
    assert choose("quality", {"C": ["budget"]}) == "B"
    with pytest.raises(engine.Abstention):
        choose("latency", {"C": ["budget"], "B": ["context"]})

