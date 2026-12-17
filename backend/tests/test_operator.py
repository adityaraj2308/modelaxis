from .conftest import account
from app import providers, consensus
from app.models import User, OperatorEvent, RequestLog
from app.db import Session
from sqlalchemy import select


def test_controls(client, workspace):
    path = "/api/admin/controls"
    body = dict(
        password="correct horse battery",
        kind="workspace",
        target=workspace,
        action="suspend",
    )
    assert client.post(path, json=body).status_code == 403
    assert client.get("/api/admin/operations").status_code == 403
    with Session() as db:
        admin = db.scalar(select(User))
        admin.is_admin = True
        db.commit()
    assert client.get("/api/admin/operations").status_code == 200
    assert client.post(path, json={**body, "password": "wrong"}).status_code == 403
    assert client.post(path, json=body).status_code == 200
    assert client.get("/api/workspaces/" + workspace + "/logs").status_code == 403
    assert client.post(path, json={**body, "action": "restore"}).status_code == 200
    assert client.get("/api/workspaces/" + workspace + "/logs").status_code == 200
    with Session() as db:
        assert len(db.scalars(select(OperatorEvent)).all()) == 2


def test_verified(client, workspace, monkeypatch):
    monkeypatch.setattr(
        providers,
        "catalogue",
        lambda: [providers.Model(n, "ollama", n.split("/")[1]) for n in consensus.POOL],
    )
    calls = []

    async def reply(*args):
        calls.append(1)
        return dict(
            choices=[
                dict(
                    message=dict(content="wrong" if len(calls) == 1 else "correct"),
                    finish_reason="stop",
                )
            ],
            usage=dict(prompt_tokens=3, completion_tokens=1),
        )

    monkeypatch.setattr(providers, "complete", reply)

    def run(**kw):
        return client.post(
            "/v1/chat/completions",
            headers={"X-Workspace-ID": workspace, "Idempotency-Key": "verification"},
            json=dict(
                model="verified",
                temperature=0,
                max_tokens=32,
                messages=[dict(role="user", content="Answer briefly")],
                **kw,
            ),
        )

    assert run(stream=True).status_code == 422
    r = run()
    assert r.status_code == 200, r.text
    assert r.json()["usage"]["total_tokens"] == 12
    assert run().json() == r.json() and len(calls) == 3
    with Session() as db:
        assert db.scalar(select(RequestLog)).input_tokens == 9


def test_no_blind_agreement():
    assert consensus.decide("Compute 5 * 8.", [("a", "12"), ("b", "12")])[0] is None
    assert consensus.decide("Question", [("a", "yes"), ("a", "yes")])[0] is None
    assert consensus.decide("Question", [("a", "Yes"), ("b", "yes")])[0] is None
    assert consensus.canonical('{"a":1,"a":2}') is None
