"""Durable admission and fail-closed reconciliation of uncertain provider spend."""

from datetime import timedelta
from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from .db import now, uid
from .models import Workspace, Reservation, RequestLog


def lookup(db, workspace, principal, key, request_hash):
    existing = db.scalar(
        select(Reservation).where(
            Reservation.workspace_id == workspace, Reservation.idempotency_key == key
        )
    )
    if existing:
        if existing.principal != principal or existing.request_hash != request_hash:
            raise HTTPException(409, "Idempotency key is bound to a different request")
        if existing.state == "completed" and existing.response:
            return existing
        raise HTTPException(
            409,
            "Request is pending or its outcome is uncertain; it will not be sent again",
        )
    return None


def reserve(db, workspace, principal, key, request_hash, amount):
    existing = lookup(db, workspace, principal, key, request_hash)
    if existing:
        return existing
    row = Reservation(
        id=uid(),
        workspace_id=workspace,
        principal=principal,
        idempotency_key=key,
        request_hash=request_hash,
        amount=amount,
        expires_at=now() + timedelta(minutes=15),
    )
    try:
        db.add(row)
        db.flush()
        result = db.execute(
            update(Workspace)
            .where(
                Workspace.id == workspace,
                Workspace.spent_micros + Workspace.reserved_micros + amount
                <= Workspace.budget_micros,
            )
            .values(reserved_micros=Workspace.reserved_micros + amount)
        )
        if result.rowcount != 1:
            db.rollback()
            raise HTTPException(402, "Workspace budget would be exceeded")
        db.commit()
        return row
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Concurrent duplicate request; retry after completion")


def settle(db, identifier, cost, response=None, state="completed"):
    row = db.scalar(
        select(Reservation).where(Reservation.id == identifier).with_for_update()
    )
    if not row or row.state != "pending":
        return False
    changed = db.execute(
        update(Reservation)
        .where(Reservation.id == identifier, Reservation.state == "pending")
        .values(state=state, response=response)
    )
    if changed.rowcount != 1:
        return False
    db.execute(
        update(Workspace)
        .where(Workspace.id == row.workspace_id)
        .values(
            reserved_micros=Workspace.reserved_micros - row.amount,
            spent_micros=Workspace.spent_micros + cost,
        )
    )
    return True


def reconcile(db):
    count = 0
    for row in db.scalars(
        select(Reservation).where(
            Reservation.state == "pending", Reservation.expires_at < now()
        )
    ):
        changed = db.execute(
            update(Reservation)
            .where(Reservation.id == row.id, Reservation.state == "pending")
            .values(state="uncertain")
        )
        if changed.rowcount != 1:
            continue
        db.execute(
            update(Workspace)
            .where(Workspace.id == row.workspace_id)
            .values(
                reserved_micros=Workspace.reserved_micros - row.amount,
                spent_micros=Workspace.spent_micros + row.amount,
            )
        )
        db.add(
            RequestLog(
                id=row.id,
                workspace_id=row.workspace_id,
                model="unknown",
                status="reconciled",
                cost_micros=row.amount,
                estimated=True,
                explanation="Expired reservation conservatively charged at reserved upper bound; provider invoice reconciliation required",
            )
        )
        count += 1
    db.commit()
    return count
