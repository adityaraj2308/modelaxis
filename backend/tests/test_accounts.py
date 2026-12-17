import hashlib
import hmac
import json
import time
from urllib.parse import urlparse, parse_qs
import httpx
from sqlalchemy import select
from app import accounts
from app.config import settings
from app.db import Session
from app.models import BillingEvent, User
from .conftest import account


def test_recovery_one_use_and_session_revocation(client, workspace, monkeypatch):
    links = []
    monkeypatch.setattr(settings(), "smtp_host", "fixture")
    monkeypatch.setattr(
        accounts, "send_mail", lambda email, subject, link: links.append(link)
    )
    assert (
        client.post(
            "/api/auth/recovery", json={"email": "owner@example.com"}
        ).status_code
        == 200
    )
    token = links[0].split("token=")[1]
    assert (
        client.post(
            "/api/auth/reset",
            json={"token": token, "password": "changed secure password"},
        ).status_code
        == 200
    )
    assert client.get("/api/me").status_code == 401
    assert (
        client.post(
            "/api/auth/reset",
            json={"token": token, "password": "changed secure password"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "owner@example.com", "password": "changed secure password"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/auth/recovery", json={"email": "bad\nemail@example.com"}
        ).status_code
        == 422
    )


def test_invitation_requires_matching_account_and_one_use(
    client, workspace, monkeypatch
):
    links = []
    monkeypatch.setattr(
        accounts, "send_mail", lambda email, subject, link: links.append(link)
    )
    assert (
        client.post(
            f"/api/workspaces/{workspace}/invitations",
            json={"email": "invitee@example.com"},
        ).status_code
        == 201
    )
    token = links[0].split("token=")[1]
    assert (
        client.post("/api/invitations/accept", json={"token": token}).status_code == 400
    )
    account(client, "invitee@example.com")
    assert (
        client.post("/api/invitations/accept", json={"token": token}).status_code == 200
    )
    assert client.get(f"/api/workspaces/{workspace}/logs").status_code == 200
    assert (
        client.post("/api/invitations/accept", json={"token": token}).status_code == 400
    )


def test_google_oauth_pkce_state_and_verified_identity(client, monkeypatch):
    monkeypatch.setattr(settings(), "google_client_id", "fixture-client")
    monkeypatch.setattr(settings(), "google_client_secret", "fixture-secret")
    response = client.get("/api/auth/google", follow_redirects=False)
    query = parse_qs(urlparse(response.headers["location"]).query)
    state = query["state"][0]
    assert query["code_challenge_method"] == ["S256"] and query["nonce"] == [state]
    assert (
        client.get("/api/auth/google/callback?code=fixture&state=bad").status_code
        == 400
    )
    original = httpx.AsyncClient

    def handler(request):
        if request.url.path.endswith("/token"):
            assert b"code_verifier=" in request.content
            return httpx.Response(200, json={"id_token": "fixture-id-token"})
        return httpx.Response(
            200,
            json={
                "aud": "fixture-client",
                "iss": "https://accounts.google.com",
                "nonce": state,
                "email_verified": "true",
                "email": "oauth@example.com",
                "exp": int(time.time()) + 1000,
            },
        )

    monkeypatch.setattr(
        accounts.httpx,
        "AsyncClient",
        lambda **kw: original(transport=httpx.MockTransport(handler), **kw),
    )
    response = client.get(
        "/api/auth/google/callback?code=fixture&state=" + state, follow_redirects=False
    )
    assert response.status_code == 307 and client.get("/api/me").status_code == 200
    assert (
        client.get("/api/auth/google/callback?code=fixture&state=" + state).status_code
        == 400
    )
    with Session() as db:
        assert not db.scalar(select(User)).is_admin


def test_stripe_signed_test_only_and_idempotent_webhook(client, workspace, monkeypatch):
    monkeypatch.setattr(settings(), "stripe_webhook_secret", "fixture-webhook")

    def post(event, valid=True):
        raw = json.dumps(event)
        ts = str(int(time.time()))
        sig = hmac.new(
            b"fixture-webhook", (ts + "." + raw).encode(), hashlib.sha256
        ).hexdigest()
        return client.post(
            "/api/billing/webhook",
            content=raw,
            headers={"Stripe-Signature": f"t={ts},v1={sig if valid else 'bad'}"},
        )

    event = {
        "id": "evt_fixture",
        "type": "checkout.session.completed",
        "livemode": False,
        "data": {
            "object": {
                "metadata": {"workspace_id": workspace},
                "amount_total": 200,
                "currency": "usd",
            }
        },
    }
    assert post(event, False).status_code == 400
    assert post(event).status_code == 200 and post(event).json()["duplicate"]
    event["livemode"] = True
    assert post(event).status_code == 400
    with Session() as db:
        assert len(db.scalars(select(BillingEvent)).all()) == 1
    # Deliberately invalid fixture exercises live-key rejection; not a credential.
    monkeypatch.setattr(settings(), "stripe_secret_key", "sk_live_disallowed")  # gitleaks:allow
    assert (
        client.post(f"/api/workspaces/{workspace}/billing/checkout").status_code == 503
    )
