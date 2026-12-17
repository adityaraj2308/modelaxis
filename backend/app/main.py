from contextlib import asynccontextmanager
from dataclasses import asdict
from typing import Literal
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import FastAPI, Depends, HTTPException, Request, Response, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, func, text, delete
from sqlalchemy.exc import IntegrityError
from .config import settings
from .db import get_db, engine
from .models import (
    User,
    Workspace,
    Membership,
    Token,
    Credential,
    RequestLog,
    Audit,
    Conversation,
    Dataset,
    Experiment,
    CacheEntry,
    SemanticEntry,
)
from .security import identity, membership, issue, hasher, cipher, audit, rate_limit
from .providers import catalogue
from .gateway import router


@asynccontextmanager
async def lifespan(app):
    settings().validate_production()
    yield
    engine.dispose()


app = FastAPI(title="ModelAxis", version="0.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings().frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-Workspace-ID",
        "Idempotency-Key",
    ],
)
app.include_router(router)
from .management import router as management_router
from .accounts import router as accounts_router
from .observability import router as observability_router, RequestControls

from .operations import router as operations_router

app.include_router(operations_router)
app.include_router(management_router)
app.include_router(accounts_router)
app.include_router(observability_router)
app.add_middleware(RequestControls)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Cache-Control"] = "no-store"
    return response


class AuthInput(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=12, max_length=128)
    workspace: str = Field(default="My workspace", min_length=1, max_length=80)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value):
        value = value.strip().lower()
        if "@" not in value or "." not in value.split("@")[-1]:
            raise ValueError("Enter a valid email address")
        return value


def session_cookie(response, raw):
    response.set_cookie(
        "modelaxis_session",
        raw,
        httponly=True,
        secure=settings().cookie_secure,
        samesite="lax",
        max_age=604800,
        path="/",
    )


@app.post("/api/auth/register", status_code=201)
def register(body: AuthInput, request: Request, response: Response, db=Depends(get_db)):
    if request.headers.get("origin") not in (None, settings().frontend_origin):
        raise HTTPException(403, "Request origin is not allowed")
    rate_limit(db, "auth:" + request.client.host, 10)
    user = User(email=body.email, password=hasher.hash(body.password))
    workspace = Workspace(name=body.workspace)
    db.add_all([user, workspace])
    try:
        db.flush()
        db.add(Membership(user_id=user.id, workspace_id=workspace.id, role="owner"))
        raw, _ = issue(db, user.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Unable to create account with that email")
    session_cookie(response, raw)
    return {"id": user.id, "email": user.email, "workspace_id": workspace.id}


@app.post("/api/auth/login")
def login(body: AuthInput, request: Request, response: Response, db=Depends(get_db)):
    if request.headers.get("origin") not in (None, settings().frontend_origin):
        raise HTTPException(403, "Request origin is not allowed")
    rate_limit(db, "auth:" + request.client.host, 10)
    user = db.scalar(select(User).where(User.email == body.email))
    try:
        if not user:
            hasher.hash(
                body.password
            )  # Keep absent-user work comparable to password verification.
            raise HTTPException(401, "Email or password is incorrect")
        hasher.verify(user.password, body.password)
        from .models import OperatorBlock

        if db.get(OperatorBlock, ("user", user.id)):
            raise HTTPException(403, "Account suspended")
    except (VerificationError, InvalidHashError):
        raise HTTPException(401, "Email or password is incorrect")
    raw, _ = issue(db, user.id)
    db.commit()
    session_cookie(response, raw)
    return {"id": user.id, "email": user.email}


@app.post("/api/auth/logout", status_code=204)
def logout(response: Response, who=Depends(identity), db=Depends(get_db)):
    db.get(Token, who.token_digest).revoked = True
    db.commit()
    response.delete_cookie("modelaxis_session", path="/")


@app.get("/api/me")
def me(who=Depends(identity), db=Depends(get_db)):
    user = db.get(User, who.user_id)
    return {"id": user.id, "email": user.email}


@app.get("/api/workspaces")
def workspaces(who=Depends(identity), db=Depends(get_db)):
    rows = db.execute(
        select(Workspace, Membership.role)
        .join(Membership)
        .where(Membership.user_id == who.user_id)
    )
    return [
        {
            "id": w.id,
            "name": w.name,
            "role": role,
            "budget_micros": w.budget_micros,
            "spent_micros": w.spent_micros,
            "reserved_micros": w.reserved_micros,
        }
        for w, role in rows
        if not who.workspace_id or who.workspace_id == w.id
    ]


class WorkspaceInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)


@app.post("/api/workspaces", status_code=201)
def create_workspace(body: WorkspaceInput, who=Depends(identity), db=Depends(get_db)):
    if who.workspace_id:
        raise HTTPException(403, "Use a browser session to create workspaces")
    workspace = Workspace(name=body.name)
    db.add(workspace)
    db.flush()
    db.add(Membership(workspace_id=workspace.id, user_id=who.user_id, role="owner"))
    db.commit()
    return {"id": workspace.id, "name": workspace.name}


@app.get("/api/models")
def models(db=Depends(get_db)):
    from .providers import permitted
    return [asdict(m) for m in permitted(db)]


@app.get("/v1/models")
def compatible_models(who=Depends(identity),db=Depends(get_db)):
    from .providers import permitted
    return {
        "object": "list",
        "data": [
            {"id": m.id, "object": "model", "created": 0, "owned_by": m.provider}
            for m in permitted(db)
        ],
    }


@app.get("/api/status")
def status(db=Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {
            "api": "operational",
            "database": "operational",
            "inference": "not probed",
            "models_configured": len(catalogue()),
        }
    except Exception:
        raise HTTPException(503, "Database unavailable")


@app.get("/api/workspaces/{workspace_id}/overview")
def overview(workspace_id: str, who=Depends(identity), db=Depends(get_db)):
    membership(workspace_id, who, db)
    count, cost, latency, tokens = db.execute(
        select(
            func.count(),
            func.coalesce(func.sum(RequestLog.cost_micros), 0),
            func.coalesce(func.avg(RequestLog.latency_ms), 0),
            func.coalesce(
                func.sum(RequestLog.input_tokens + RequestLog.output_tokens), 0
            ),
        ).where(RequestLog.workspace_id == workspace_id)
    ).one()
    distribution = db.execute(
        select(RequestLog.model, func.count())
        .where(RequestLog.workspace_id == workspace_id)
        .group_by(RequestLog.model)
    ).all()
    return {
        "requests": count,
        "cost_micros": cost,
        "average_latency_ms": round(latency),
        "tokens": tokens,
        "distribution": [{"model": m, "requests": n} for m, n in distribution],
    }


@app.get("/api/workspaces/{workspace_id}/logs")
def logs(workspace_id: str, offset: int = 0, who=Depends(identity), db=Depends(get_db)):
    membership(workspace_id, who, db)
    return db.scalars(
        select(RequestLog)
        .where(RequestLog.workspace_id == workspace_id)
        .order_by(RequestLog.created_at.desc())
        .offset(max(0, offset))
        .limit(50)
    ).all()


@app.get("/api/workspaces/{workspace_id}/keys")
def keys(workspace_id: str, who=Depends(identity), db=Depends(get_db)):
    membership(workspace_id, who, db, admin=True)
    return [
        {
            "id": k.id,
            "name": k.name,
            "prefix": k.prefix,
            "revoked": k.revoked,
            "expires_at": k.expires_at,
        }
        for k in db.scalars(select(Token).where(Token.workspace_id == workspace_id))
    ]


@app.post("/api/workspaces/{workspace_id}/keys", status_code=201)
def create_key(
    workspace_id: str, body: WorkspaceInput, who=Depends(identity), db=Depends(get_db)
):
    membership(workspace_id, who, db, admin=True)
    raw, token = issue(db, who.user_id, workspace_id, body.name)
    audit(db, workspace_id, who, "key.created:" + token.id)
    db.commit()
    return {"key": raw, "id": token.id}


@app.delete("/api/workspaces/{workspace_id}/keys/{key_id}", status_code=204)
def revoke_key(
    workspace_id: str, key_id: str, who=Depends(identity), db=Depends(get_db)
):
    membership(workspace_id, who, db, admin=True)
    token = db.scalar(
        select(Token).where(Token.workspace_id == workspace_id, Token.id == key_id)
    )
    if not token:
        raise HTTPException(404, "Key not found")
    token.revoked = True
    audit(db, workspace_id, who, "key.revoked:" + key_id)
    db.commit()


class ProviderInput(BaseModel):
    key: str = Field(min_length=10, max_length=500)


@app.get("/api/workspaces/{workspace_id}/providers")
def providers(workspace_id: str, who=Depends(identity), db=Depends(get_db)):
    membership(workspace_id, who, db, admin=True)
    return [
        {"provider": c.provider, "configured": True}
        for c in db.scalars(
            select(Credential).where(Credential.workspace_id == workspace_id)
        )
    ]


@app.post("/api/workspaces/{workspace_id}/providers/openai", status_code=204)
def save_provider(
    workspace_id: str, body: ProviderInput, who=Depends(identity), db=Depends(get_db)
):
    membership(workspace_id, who, db, admin=True)
    db.merge(
        Credential(
            workspace_id=workspace_id,
            provider="openai",
            ciphertext=cipher().encrypt(body.key.encode()).decode(),
        )
    )
    db.execute(delete(CacheEntry).where(CacheEntry.workspace_id == workspace_id))
    db.execute(delete(SemanticEntry).where(SemanticEntry.workspace_id == workspace_id))
    audit(db, workspace_id, who, "provider.updated:openai")
    db.commit()


@app.delete("/api/workspaces/{workspace_id}/providers/openai", status_code=204)
def remove_provider(workspace_id: str, who=Depends(identity), db=Depends(get_db)):
    membership(workspace_id, who, db, admin=True)
    db.execute(
        delete(Credential).where(
            Credential.workspace_id == workspace_id, Credential.provider == "openai"
        )
    )
    db.execute(delete(CacheEntry).where(CacheEntry.workspace_id == workspace_id))
    db.execute(delete(SemanticEntry).where(SemanticEntry.workspace_id == workspace_id))
    audit(db, workspace_id, who, "provider.removed:openai")
    db.commit()


class BudgetInput(BaseModel):
    budget_micros: int = Field(ge=0, le=1_000_000_000_000)


@app.patch("/api/workspaces/{workspace_id}/budget")
def budget(
    workspace_id: str, body: BudgetInput, who=Depends(identity), db=Depends(get_db)
):
    membership(workspace_id, who, db, admin=True)
    db.get(Workspace, workspace_id).budget_micros = body.budget_micros
    audit(db, workspace_id, who, "budget.updated")
    db.commit()
    return body


@app.get("/api/workspaces/{workspace_id}/team")
def team(workspace_id: str, who=Depends(identity), db=Depends(get_db)):
    membership(workspace_id, who, db)
    return [
        {"id": u.id, "email": u.email, "role": m.role}
        for u, m in db.execute(
            select(User, Membership)
            .join(Membership)
            .where(Membership.workspace_id == workspace_id)
        )
    ]


class MemberInput(BaseModel):
    email: str = Field(max_length=254)
    role: Literal["member", "admin"] = "member"


@app.post("/api/workspaces/{workspace_id}/team", status_code=201)
def add_member(
    workspace_id: str, body: MemberInput, who=Depends(identity), db=Depends(get_db)
):
    actor = membership(workspace_id, who, db, admin=True)
    if body.role == "admin" and actor.role != "owner":
        raise HTTPException(403, "Only owners can grant admin access")
    user = db.scalar(select(User).where(User.email == body.email.lower().strip()))
    if not user:
        raise HTTPException(404, "This person must register before being added")
    if db.get(Membership, (user.id, workspace_id)):
        raise HTTPException(409, "Already a workspace member")
    db.add(Membership(user_id=user.id, workspace_id=workspace_id, role=body.role))
    audit(db, workspace_id, who, "member.added:" + user.id)
    db.commit()
    return {"email": user.email, "role": body.role}


@app.delete("/api/workspaces/{workspace_id}/team/{user_id}", status_code=204)
def remove_member(
    workspace_id: str, user_id: str, who=Depends(identity), db=Depends(get_db)
):
    actor = membership(workspace_id, who, db, admin=True)
    target = db.get(Membership, (user_id, workspace_id))
    if not target:
        raise HTTPException(404, "Member not found")
    if target.role == "owner" or (target.role == "admin" and actor.role != "owner"):
        raise HTTPException(403, "Cannot remove this role")
    db.delete(target)
    for token in db.scalars(
        select(Token).where(
            Token.user_id == user_id, Token.workspace_id == workspace_id
        )
    ):
        token.revoked = True
    audit(db, workspace_id, who, "member.removed:" + user_id)
    db.commit()


class MemberRole(BaseModel):
    role: Literal["member", "admin"]


@app.patch("/api/workspaces/{workspace_id}/team/{user_id}")
def change_member_role(
    workspace_id: str,
    user_id: str,
    body: MemberRole,
    who=Depends(identity),
    db=Depends(get_db),
):
    actor = membership(workspace_id, who, db, admin=True)
    if actor.role != "owner":
        raise HTTPException(403, "Only owners can change roles")
    target = db.get(Membership, (user_id, workspace_id))
    if not target:
        raise HTTPException(404, "Member not found")
    if target.role == "owner":
        raise HTTPException(403, "Owner transfer is not supported by this operation")
    target.role = body.role
    audit(db, workspace_id, who, "member.role.updated:" + user_id + ":" + body.role)
    db.commit()
    return {"id": user_id, "role": target.role}


@app.get("/api/workspaces/{workspace_id}/audit")
def audit_log(workspace_id: str, who=Depends(identity), db=Depends(get_db)):
    membership(workspace_id, who, db, admin=True)
    return db.scalars(
        select(Audit)
        .where(Audit.workspace_id == workspace_id)
        .order_by(Audit.created_at.desc())
        .limit(100)
    ).all()


class ConversationInput(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    messages: list[dict] = Field(max_length=100)


@app.get("/api/workspaces/{workspace_id}/conversations")
def conversations(workspace_id: str, who=Depends(identity), db=Depends(get_db)):
    membership(workspace_id, who, db)
    return db.scalars(
        select(Conversation)
        .where(Conversation.workspace_id == workspace_id)
        .order_by(Conversation.created_at.desc())
        .limit(50)
    ).all()


@app.post("/api/workspaces/{workspace_id}/conversations", status_code=201)
def save_conversation(
    workspace_id: str,
    body: ConversationInput,
    who=Depends(identity),
    db=Depends(get_db),
):
    membership(workspace_id, who, db)
    import json

    if len(json.dumps(body.messages)) > 250000:
        raise HTTPException(413, "Conversation too large")
    row = Conversation(workspace_id=workspace_id, **body.model_dump())
    db.add(row)
    db.commit()
    return row


@app.delete(
    "/api/workspaces/{workspace_id}/conversations/{conversation_id}", status_code=204
)
def delete_conversation(
    workspace_id: str, conversation_id: str, who=Depends(identity), db=Depends(get_db)
):
    membership(workspace_id, who, db)
    db.execute(
        delete(Conversation).where(
            Conversation.workspace_id == workspace_id,
            Conversation.id == conversation_id,
        )
    )
    db.commit()


class Observation(BaseModel):
    partition: Literal["train", "validation", "calibration", "test"] | None = None
    category: str = Field(default="general", max_length=40)
    group_id: str | None = Field(default=None, max_length=120)
    prompt: str = Field(min_length=1, max_length=8000)
    model: str = Field(min_length=1, max_length=100)
    quality: float = Field(ge=0, le=1)
    cost_micros: float = Field(ge=0, le=1e9)
    latency_ms: float = Field(ge=0, le=1e7)


class DatasetInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    rows: list[Observation] = Field(min_length=1, max_length=5000)


@app.post("/api/workspaces/{workspace_id}/datasets", status_code=201)
def upload_dataset(
    workspace_id: str, body: DatasetInput, who=Depends(identity), db=Depends(get_db)
):
    membership(workspace_id, who, db, admin=True)
    pairs = [(r.prompt, r.model) for r in body.rows]
    if len(pairs) != len(set(pairs)):
        raise HTTPException(422, "Each prompt/model pair must be unique")
    row = Dataset(
        workspace_id=workspace_id,
        name=body.name,
        rows=[r.model_dump() for r in body.rows],
    )
    db.add(row)
    audit(db, workspace_id, who, "dataset.uploaded")
    db.commit()
    return {"id": row.id, "name": row.name, "rows": len(row.rows)}


@app.get("/api/workspaces/{workspace_id}/datasets")
def datasets(workspace_id: str, who=Depends(identity), db=Depends(get_db)):
    membership(workspace_id, who, db)
    return [
        {"id": r.id, "name": r.name, "rows": len(r.rows), "created_at": r.created_at}
        for r in db.scalars(select(Dataset).where(Dataset.workspace_id == workspace_id))
    ]


@app.post(
    "/api/workspaces/{workspace_id}/datasets/{dataset_id}/experiments", status_code=202
)
def experiment(
    workspace_id: str,
    dataset_id: str,
    background: BackgroundTasks,
    who=Depends(identity),
    db=Depends(get_db),
):
    membership(workspace_id, who, db, admin=True)
    dataset = db.get(Dataset, dataset_id)
    if not dataset or dataset.workspace_id != workspace_id:
        raise HTTPException(404, "Dataset not found")
    row = Experiment(workspace_id=workspace_id, dataset_id=dataset_id)
    db.add(row)
    db.commit()
    from .workers import run_experiment

    if settings().redis_url:
        try:
            run_experiment.delay(row.id)
        except Exception:
            row.status = "failed"
            row.result = {
                "error": "Worker queue unavailable; retry when Redis is healthy"
            }
            db.commit()
            raise HTTPException(503, "Worker queue unavailable")
    else:
        background.add_task(run_experiment.run, row.id)
    return {"id": row.id, "status": row.status}


@app.get("/api/workspaces/{workspace_id}/experiments")
def experiments(workspace_id: str, who=Depends(identity), db=Depends(get_db)):
    membership(workspace_id, who, db)
    return db.scalars(
        select(Experiment)
        .where(Experiment.workspace_id == workspace_id)
        .order_by(Experiment.created_at.desc())
        .limit(30)
    ).all()
