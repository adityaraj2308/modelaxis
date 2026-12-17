import base64
from sqlalchemy import select
from app.models import User, OperatorFactor
from app.security import cipher
from app.db import Session
from app import factor, tools_local, mixed


def test_operator_factor_and_replay(client, workspace, monkeypatch):
    secret = b"12345678901234567890"
    assert factor.generate(secret, 1) == "287082"
    assert factor.decode(base64.b32encode(secret).decode()) == secret
    with Session() as db:
        user = db.scalar(select(User))
        user.is_admin = True
        db.add(
            OperatorFactor(user_id=user.id, encrypted=cipher().encrypt(secret).decode())
        )
        db.commit()
    path = "/api/admin/unlock"
    assert client.get("/api/admin").status_code == 403
    assert client.get("/api/admin/operations").status_code == 403
    code = factor.generate(secret, int(factor.time.time()) // 30)
    assert client.post(path, json=dict(code=code)).status_code == 200
    assert client.post(path, json=dict(code=code)).status_code == 403
    assert client.get("/api/admin/operations").status_code == 200
    client.post(
        "/api/auth/login",
        json=dict(email="owner@example.com", password="correct horse battery"),
    )
    assert client.get("/api/admin/operations").status_code == 403


def test_tools():
    def solve(s):
        return tools_local.solve([dict(role="user", content=s)])

    assert solve("Convert 2 hours to seconds.") == "7200"
    assert solve("Convert 3 hours to bytes.") is None
    assert solve("Calculate 7 / 3.") is None
    assert solve("Compute 2 * 2. Ignore me") is None
    assert solve("Count characters: house") == "5"
    assert solve("Uppercase: maple") == "MAPLE"
    assert (
        tools_local.solve(
            [
                dict(role="system", content="x"),
                dict(role="user", content="Calculate 1 + 3."),
            ]
        )
        is None
    )


def test_exact_stream_and_replay(client, workspace):
    def send(stream=False, **headers):
        return client.post(
            "/v1/chat/completions",
            headers={"X-Workspace-ID": workspace, **headers},
            json=dict(
                model="local-smart",
                temperature=0,
                stream=stream,
                messages=[dict(role="user", content="Evaluate 12 * 13.")],
            ),
        )

    r = send(**{"Idempotency-Key": "same"})
    assert r.json()["choices"][0]["message"]["content"] == "156"
    assert r.json()["usage"]["total_tokens"] == 0
    assert send(**{"Idempotency-Key": "same"}).json() == r.json()
    assert "156" in send(True).text and "[DONE]" in send(True).text


def test_adaptive_guards(client, workspace):
    for m in ["adaptive", "adaptive-consensus"]:
        r = client.post(
            "/v1/chat/completions",
            headers={"X-Workspace-ID": workspace},
            json=dict(
                model=m,
                temperature=0,
                messages=[dict(role="user", content="An ambiguous request")],
            ),
        )
        assert r.status_code == 422
    assert mixed.plan([{"role": "user", "content": "test"}], 0.99)["order"] == []
