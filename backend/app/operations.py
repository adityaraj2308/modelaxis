"""Operator reads exclude prompts, credentials, answers and token digests."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import select, func, update
from sqlalchemy.exc import IntegrityError
from argon2.exceptions import VerificationError, InvalidHashError
from typing import Literal
from .models import (
    BillingEvent,
    RoutingPolicy,
    Reservation,
    OperatorBlock,
    OperatorEvent,
    User,
    Workspace,
    Membership,
    Token,
    RequestLog,
    RoutingArtifact,
    Dataset,
    Subscription,
)
from .db import get_db
from .security import identity, hasher, rate_limit
from .management import superadmin
from .providers import registered

router = APIRouter(prefix="/api/admin")


class Change(BaseModel):
    kind: Literal["user", "workspace", "model", "provider"]
    target: str = Field(min_length=1, max_length=120)
    action: Literal["suspend", "restore", "revoke"]
    password: SecretStr = Field(min_length=1, max_length=128)


@router.post("/controls")
def change(body: Change, who=Depends(identity), db=Depends(get_db)):
    authorize_change(body, who, db)
    k, t = body.kind, body.target
    if k == "user":
        user = db.get(User, t)
        if not user or user.is_admin:
            raise HTTPException(409, "Administrator accounts are managed offline")
    elif k == "workspace":
        if not db.get(Workspace, t):
            raise HTTPException(404, "Workspace missing")
    elif t not in {m.id if k == "model" else m.provider for m in registered(db)}:
        raise HTTPException(404, "Unavailable catalogue entry")
    block = db.get(OperatorBlock, (k, t))
    if body.action == "revoke":
        if k != "user":
            raise HTTPException(422, "Select a user")
    elif body.action == "suspend" and not block:
        db.add(OperatorBlock(kind=k, target=t))
    elif body.action == "restore" and block:
        db.delete(block)
    else:
        raise HTTPException(409, "State changed, refresh the console")
    if k == "user" and body.action != "restore":
        db.execute(update(Token).where(Token.user_id == t).values(revoked=True))
    db.add(OperatorEvent(actor=who.user_id, action=body.action, kind=k, target=t))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Concurrent change")
    return {"applied": True}


@router.get("/operations")
def operations(q: str = "", page: int = 1, who=Depends(identity), db=Depends(get_db)):
    superadmin(who, db)
    if not 1 <= page <= 10000:
        raise HTTPException(422, "Invalid page")
    if len(q) > 100:
        raise HTTPException(422, "Search too long")
    blocks = {(b.kind, b.target) for b in db.scalars(select(OperatorBlock))}

    def resource(kind, id, label, **fields):
        return dict(
            kind=kind, id=id, label=label, blocked=(kind, id) in blocks, **fields
        )

    def count(cls):
        return db.scalar(select(func.count()).select_from(cls))

    users = [
        resource("user", u.id, u.email, admin=u.is_admin)
        for u in db.scalars(
            select(User)
            .where(User.email.icontains(q, autoescape=True))
            .order_by(User.email, User.id)
            .offset((page - 1) * 25)
            .limit(26)
        )
    ]
    members = (
        select(func.count())
        .select_from(Membership)
        .where(Membership.workspace_id == Workspace.id)
        .scalar_subquery()
    )
    spaces = [
        resource(
            "workspace",
            w.id,
            w.name,
            members=n,
            spent=w.spent_micros,
            budget=w.budget_micros,
        )
        for w, n in db.execute(
            select(Workspace, members)
            .where(Workspace.name.icontains(q, autoescape=True))
            .order_by(Workspace.name, Workspace.id)
            .offset((page - 1) * 25)
            .limit(26)
        )
    ]
    from .config import settings
    from .security import redis_client
    import os
    from redis.exceptions import RedisError

    health = [
        dict(service="Database", state="Query succeeded"),
        dict(service="API", state="Serving this response"),
    ]
    if settings().redis_url:
        try:
            pending = redis_client(settings().redis_url).llen(
                os.getenv("CELERY_QUEUE", "celery")
            )
            health.append(
                dict(
                    service="Redis",
                    state=f"Reachable · {pending} waiting in default priority queue",
                )
            )
        except RedisError:
            health.append(dict(service="Redis", state="Unavailable"))
    else:
        health.append(dict(service="Redis", state="Not configured"))
    for status, n in db.execute(
        select(Reservation.state, func.count()).group_by(Reservation.state)
    ):
        health.append(dict(service="Reservations", state=f"{status} · {n}"))
    from .policy_store import status as policy_status
    models = registered(db)
    usage = [
        dict(model=m, status=s, requests=n, mean_ms=round(ms), hits=h)
        for m, s, n, ms, h in db.execute(
            select(
                RequestLog.model,
                RequestLog.status,
                func.count(),
                func.avg(RequestLog.latency_ms),
                func.count().filter(RequestLog.cached),
            ).group_by(RequestLog.model, RequestLog.status)
        )
    ]
    return dict(
        totals=dict(
            users=count(User),
            workspaces=count(Workspace),
            requests=count(RequestLog),
            datasets=count(Dataset),
            subscriptions=count(Subscription),
        ),
        health=health,
        subscriptions=[
            dict(workspace=w, status=s, ending="Yes" if end else "No")
            for w, s, end in db.execute(
                select(
                    Subscription.workspace_id,
                    Subscription.status,
                    Subscription.cancel_at_period_end,
                )
                .order_by(Subscription.event_created.desc())
                .limit(100)
            )
        ],
        billing=[
            dict(workspace=w, event=t, amount_minor=a, currency=c, created=d)
            for w, t, a, c, d in db.execute(
                select(
                    BillingEvent.workspace_id,
                    BillingEvent.event_type,
                    BillingEvent.amount,
                    BillingEvent.currency,
                    BillingEvent.created_at,
                )
                .order_by(BillingEvent.created_at.desc())
                .limit(100)
            )
        ],
        policies=[
            dict(
                workspace=p.workspace_id,
                active=p.active_artifact or "None",
                floor=p.preferences.get("minimum_quality", 0.7),
                policy=p.preferences.get("policy", "balanced"),
            )
            for p in db.scalars(
                select(RoutingPolicy).order_by(RoutingPolicy.workspace_id).limit(100)
            )
        ],
        qualification=policy_status(),
        users=users[:25],
        more_users=len(users) > 25,
        more_workspaces=len(spaces) > 25,
        workspaces=spaces[:25],
        models=[
            resource(
                "model",
                m.id,
                m.id,
                provider=m.provider,
                pricing=[m.input_micros, m.output_micros],
                capabilities=m.capabilities,
            )
            for m in models
        ],
        providers=[
            resource("provider", p, p) for p in sorted({m.provider for m in models})
        ],
        usage=usage,
        jobs=[
            dict(version=i, status=s, created=d)
            for i, s, d in db.execute(
                select(
                    RoutingArtifact.id,
                    RoutingArtifact.status,
                    RoutingArtifact.created_at,
                )
                .order_by(RoutingArtifact.created_at.desc())
                .limit(50)
            )
        ],
        events=[
            dict(
                actor=e.actor,
                action=e.action,
                kind=e.kind,
                target=e.target,
                created=e.created_at,
            )
            for e in db.scalars(
                select(OperatorEvent)
                .order_by(OperatorEvent.created_at.desc())
                .limit(100)
            )
        ],
    )


class Verification(BaseModel):
    code: SecretStr = Field(min_length=6, max_length=6)


@router.post("/unlock")
def unlock_operator(body: Verification, who=Depends(identity), db=Depends(get_db)):
    from .factor import unlock

    code = body.code.get_secret_value()
    if not code.isascii() or not code.isdigit():
        raise HTTPException(422, "Use six digits")
    return unlock(db, who, code)


def authorize_change(body, who, db):
    superadmin(who, db)
    rate_limit(db, "operator:" + who.user_id, 10)
    actor = db.scalar(select(User).where(User.id == who.user_id).with_for_update())
    if not actor.is_admin:
        raise HTTPException(403, "Role revoked")
    try:
        hasher.verify(actor.password, body.password.get_secret_value())
    except (VerificationError, InvalidHashError):
        raise HTTPException(403, "Reauthentication failed")


class Registration(BaseModel):
    provider: Literal["openai", "groq", "gemini", "deepseek", "anthropic"]
    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
    input_micros: float = Field(ge=0, le=1000000, allow_inf_nan=False)
    output_micros: float = Field(ge=0, le=1000000, allow_inf_nan=False)
    password: SecretStr = Field(min_length=1, max_length=128)
    confirm: str = Field(max_length=100)


@router.post("/registry", status_code=201)
def register_model(body: Registration, who=Depends(identity), db=Depends(get_db)):
    from .models import RegistryEntry

    authorize_change(body, who, db)
    key = body.provider + "/" + body.name
    if key != body.confirm:
        raise HTTPException(422, "Confirm the exact provider/model identifier")
    if any(m.id == key for m in registered(db)):
        raise HTTPException(409, "Model already registered")
    db.add(RegistryEntry(id=key, spec=body.model_dump(exclude={"password", "confirm"})))
    db.add(OperatorBlock(kind="model", target=key))
    db.add(
        OperatorEvent(actor=who.user_id, action="register", kind="model", target=key)
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Concurrent change")
    return {"id": key, "blocked": True}
