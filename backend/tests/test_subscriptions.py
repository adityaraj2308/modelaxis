import hashlib, hmac, json, time
import httpx
from app.config import settings
from app import accounts
from .conftest import account


def signed(client, event):
    raw = json.dumps(event)
    timestamp = str(int(time.time()))
    signature = hmac.new(
        b"fixture-webhook", (timestamp + "." + raw).encode(), hashlib.sha256
    ).hexdigest()
    return client.post(
        "/api/billing/webhook",
        content=raw,
        headers={"Stripe-Signature": f"t={timestamp},v1={signature}"},
    )


def test_subscription_lifecycle_stale_events_and_tenant_portal(
    client, workspace, monkeypatch
):
    monkeypatch.setattr(settings(), "stripe_webhook_secret", "fixture-webhook")
    monkeypatch.setattr(
        settings(), "stripe_secret_key", "sk_test_fixture_only"
    )  # gitleaks:allow
    base = {
        "livemode": False,
        "data": {
            "object": {
                "id": "sub_fixture",
                "customer": "cus_fixture",
                "metadata": {"workspace_id": workspace},
                "status": "active",
            }
        },
    }
    event = {
        **base,
        "id": "evt_active",
        "created": 10,
        "type": "customer.subscription.created",
    }
    assert signed(client, event).status_code == 200
    assert (
        client.get(f"/api/workspaces/{workspace}/billing").json()["subscription"][
            "status"
        ]
        == "active"
    )
    deleted = {
        **base,
        "id": "evt_cancel",
        "created": 20,
        "type": "customer.subscription.deleted",
    }
    assert signed(client, deleted).status_code == 200
    assert (
        signed(client, {**event, "id": "evt_stale", "created": 15}).status_code == 200
    )
    assert (
        client.get(f"/api/workspaces/{workspace}/billing").json()["subscription"][
            "status"
        ]
        == "canceled"
    )
    original = httpx.AsyncClient

    def handler(request):
        assert b"customer=cus_fixture" in request.content
        return httpx.Response(
            200,
            json={
                "livemode": False,
                "url": "https://billing.stripe.com/p/session?secret=fixture",
            },
        )

    monkeypatch.setattr(
        accounts.httpx,
        "AsyncClient",
        lambda **kw: original(transport=httpx.MockTransport(handler), **kw),
    )
    assert client.post(f"/api/workspaces/{workspace}/billing/portal").status_code == 200
    account(client, "other-subscription@example.test")
    assert client.post(f"/api/workspaces/{workspace}/billing/portal").status_code == 403


def test_live_portal_and_unbound_customer_rejected(client, workspace, monkeypatch):
    assert client.post(f"/api/workspaces/{workspace}/billing/portal").status_code == 503
    monkeypatch.setattr(
        settings(), "stripe_secret_key", "sk_test_fixture_only"
    )  # gitleaks:allow
    assert client.post(f"/api/workspaces/{workspace}/billing/portal").status_code == 409
