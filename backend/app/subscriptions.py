"""Signed, test-only subscription lifecycle. No entitlement or prepaid-credit invention."""

from sqlalchemy import select
from .models import Subscription, Workspace
from .db import now


def apply_event(db, workspace, event):
    # Serialize first-time inserts too: the subscription row may not exist yet.
    db.scalar(select(Workspace).where(Workspace.id == workspace).with_for_update())
    obj = event["data"]["object"]
    kind = event["type"]
    if kind not in (
        "checkout.session.completed",
        "customer.subscription.created",
        "customer.subscription.updated",
        "customer.subscription.deleted",
    ):
        return
    created = int(event.get("created", 0))
    priority = (
        3
        if kind.endswith(".deleted")
        else 2
        if kind.startswith("customer.subscription")
        else 1
    )
    row = db.scalar(
        select(Subscription)
        .where(Subscription.workspace_id == workspace)
        .with_for_update()
    )
    if row and (created, priority) < (row.event_created, row.event_priority):
        return
    if row is None:
        row = Subscription(workspace_id=workspace)
        db.add(row)
    if obj.get("customer"):
        row.customer_id = obj["customer"]
    if kind == "checkout.session.completed":
        row.subscription_id = obj.get("subscription")
        row.status = "pending_confirmation"
    else:
        row.subscription_id = obj["id"]
        row.status = (
            "canceled" if kind.endswith(".deleted") else obj.get("status", "unknown")
        )
        row.cancel_at_period_end = bool(obj.get("cancel_at_period_end", False))
    row.event_created = created
    row.event_priority = priority
    row.updated_at = now()


def public_state(row):
    return (
        {
            "status": row.status,
            "cancel_at_period_end": row.cancel_at_period_end,
            "updated_at": row.updated_at,
            "portal_available": bool(row.customer_id),
        }
        if row
        else {"status": "not_subscribed", "portal_available": False}
    )
