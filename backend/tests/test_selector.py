import pytest
from app.selector import route, FAST, MODEL, features


def test_pair_decision():
    brief = [
        dict(
            role="user",
            content="Explain why a database needs an index in one sentence.",
        )
    ]
    schema = [dict(role="user", content="Write a JSON array with records x and y.")]
    assert route(brief, [FAST, MODEL])["order"] == [FAST, MODEL]
    assert route(schema, [FAST, MODEL])["order"] == [MODEL]
    assert route(brief, [MODEL])["order"] == [MODEL]
    assert features(schema + brief) != features(brief)
    with pytest.raises(ValueError):
        route(schema, [FAST])
    with pytest.raises(ValueError):
        route(brief, [FAST, MODEL], floor=0.95)


def test_smart_tool_replay(client, workspace):
    args = dict(
        headers={"X-Workspace-ID": workspace, "Idempotency-Key": "dual"},
        json=dict(
            model="smart",
            messages=[dict(role="user", content="Compute 12 * 15.")],
            temperature=0,
        ),
    )
    res = client.post("/v1/chat/completions", **args)
    assert res.status_code == 200 and res.json()["model"] == "modelaxis/exact"
    assert client.post("/v1/chat/completions", **args).json() == res.json()
    args["json"]["preference"] = "latency"
    assert client.post("/v1/chat/completions", **args).status_code == 409


def test_admin_pages_protected(client, workspace):
    assert client.get("/api/admin/operations?page=2").status_code == 403


def test_registry(client, workspace):
    from app.db import Session
    from app.models import User, RegistryEntry
    from app.providers import permitted
    from sqlalchemy import select

    path = "/api/admin/registry"
    body = dict(
        name="test-id",
        provider="openai",
        confirm="openai/test-id",
        password="correct horse battery",
        input_micros=1,
        output_micros=2,
    )
    assert client.post(path, json=body).status_code == 403
    with Session() as db:
        db.scalar(select(User)).is_admin = True
        db.commit()
    for k, v, code in [
        ("confirm", "incorrect", 422),
        ("password", "wrong", 403),
        ("name", "invalid/path", 422),
        ("input_micros", -1, 422),
    ]:
        assert client.post(path, json={**body, k: v}).status_code == code
    assert client.post(path, json=body).status_code == 201
    assert client.post(path, json=body).status_code == 409
    with Session() as db:
        assert "password" not in db.get(RegistryEntry, body["confirm"]).spec
        assert body["confirm"] not in {m.id for m in permitted(db)}
    assert (
        client.post(
            "/api/admin/controls",
            json=dict(
                password=body["password"],
                action="restore",
                target=body["confirm"],
                kind="model",
            ),
        ).status_code
        == 200
    )
    with Session() as db:
        assert body["confirm"] in {m.id for m in permitted(db)}
