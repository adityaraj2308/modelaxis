from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from sqlalchemy import select, delete, func
from .db import get_db
from .models import (
    RoutingArtifact,
    RoutingPolicy,
    Dataset,
    Credential,
    SemanticEntry,
    CacheEntry,
    RequestLog,
    Reservation,
    Feedback,
    User,
    Workspace,
)
from .security import identity, membership, audit, cipher
from . import providers, intelligence
from .config import settings

router = APIRouter()


class Preferences(BaseModel):
    policy: Literal["balanced", "quality", "cost", "latency"] = "balanced"
    quality_weight: float = Field(default=1, ge=0, le=2)
    minimum_quality: float = Field(default=0.7, ge=0, le=1)
    minimum_reliability: float = Field(default=0, ge=0, le=1)
    local_only: bool = False
    cost_weight: float = Field(default=0.5, ge=0, le=1)
    latency_weight: float = Field(default=0.3, ge=0, le=1)
    reliability_weight: float = Field(default=0.2, ge=0, le=1)
    max_cost_micros: float = Field(default=1e9, ge=0, le=1e12)
    max_latency_ms: float = Field(default=120000, ge=1, le=1e9)


@router.get("/api/workspaces/{workspace_id}/routing")
def registry(workspace_id: str, who=Depends(identity), db=Depends(get_db)):
    membership(workspace_id, who, db)
    policy = db.get(RoutingPolicy, workspace_id)
    artifacts = db.scalars(
        select(RoutingArtifact)
        .where(RoutingArtifact.workspace_id == workspace_id)
        .order_by(RoutingArtifact.created_at.desc())
        .limit(30)
    ).all()
    return {
        "active_version": policy.active_artifact if policy else None,
        "preferences": policy.preferences if policy else Preferences().model_dump(),
        "versions": [
            {
                "id": a.id,
                "status": a.status,
                "dataset_id": a.dataset_id,
                "metadata": a.metadata_json,
                "created_at": a.created_at,
            }
            for a in artifacts
        ],
    }


@router.patch("/api/workspaces/{workspace_id}/routing")
def preferences(
    workspace_id: str, body: Preferences, who=Depends(identity), db=Depends(get_db)
):
    membership(workspace_id, who, db, admin=True)
    policy = db.get(RoutingPolicy, workspace_id) or RoutingPolicy(
        workspace_id=workspace_id
    )
    policy.preferences = body.model_dump()
    db.add(policy)
    audit(db, workspace_id, who, "routing.preferences.updated")
    db.commit()
    return policy.preferences


@router.post(
    "/api/workspaces/{workspace_id}/datasets/{dataset_id}/train", status_code=202
)
def train(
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
    artifact = RoutingArtifact(workspace_id=workspace_id, dataset_id=dataset_id)
    db.add(artifact)
    audit(db, workspace_id, who, "routing.training.queued")
    db.commit()
    from .workers import train_router

    try:
        if settings().redis_url:
            train_router.delay(artifact.id)
        else:
            background.add_task(train_router.run, artifact.id)
    except Exception:
        from sqlalchemy import update

        db.execute(
            update(RoutingArtifact)
            .where(
                RoutingArtifact.id == artifact.id, RoutingArtifact.status == "queued"
            )
            .values(status="failed", metadata_json={"error": "Queue unavailable"})
        )
        db.commit()
        raise HTTPException(503, "Queue unavailable")
    return {"id": artifact.id, "status": artifact.status}


@router.post("/api/workspaces/{workspace_id}/routing/{version}/activate")
def activate(
    workspace_id: str, version: str, who=Depends(identity), db=Depends(get_db)
):
    membership(workspace_id, who, db, admin=True)
    artifact = db.get(RoutingArtifact, version)
    if (
        not artifact
        or artifact.workspace_id != workspace_id
        or artifact.status != "ready"
    ):
        raise HTTPException(404, "Ready artifact not found")
    try:
        intelligence.validate(artifact.payload, artifact.signature)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    policy = db.get(RoutingPolicy, workspace_id) or RoutingPolicy(
        workspace_id=workspace_id, preferences=Preferences().model_dump()
    )
    policy.active_artifact = version
    db.add(policy)
    audit(db, workspace_id, who, "routing.activated:" + version)
    db.commit()
    return {"active_version": version}


class Preview(BaseModel):
    explain_abstention: bool = False
    prompt: str = Field(min_length=1, max_length=32000)


@router.post("/api/workspaces/{workspace_id}/routing/preview")
def preview(
    workspace_id: str, body: Preview, who=Depends(identity), db=Depends(get_db)
):
    membership(workspace_id, who, db)
    try:
        name, explanation = intelligence.route(
            db,
            workspace_id,
            body.prompt,
            0.7,
            {m.id: m for m in providers.permitted(db)},
        )
        return {"model": name, "explanation": explanation}
    except intelligence.Abstention as exc:
        if body.explain_abstention:
            return {"model": None, "explanation": exc.details}
        raise HTTPException(422, str(exc))
    except ValueError as exc:
        raise HTTPException(422, str(exc))


class ProviderKey(BaseModel):
    key: str = Field(min_length=10, max_length=500)


@router.post("/api/workspaces/{workspace_id}/credentials/{provider}", status_code=204)
def credential(
    workspace_id: str,
    provider: str,
    body: ProviderKey,
    who=Depends(identity),
    db=Depends(get_db),
):
    membership(workspace_id, who, db, admin=True)
    if provider not in providers.endpoints():
        raise HTTPException(404, "Provider is not configured by the operator")
    db.merge(
        Credential(
            workspace_id=workspace_id,
            provider=provider,
            ciphertext=cipher().encrypt(body.key.encode()).decode(),
        )
    )
    db.execute(delete(CacheEntry).where(CacheEntry.workspace_id == workspace_id))
    db.execute(delete(SemanticEntry).where(SemanticEntry.workspace_id == workspace_id))
    audit(db, workspace_id, who, "provider.updated:" + provider)
    db.commit()


@router.delete("/api/workspaces/{workspace_id}/credentials/{provider}", status_code=204)
def remove_credential(
    workspace_id: str, provider: str, who=Depends(identity), db=Depends(get_db)
):
    membership(workspace_id, who, db, admin=True)
    db.execute(
        delete(Credential).where(
            Credential.workspace_id == workspace_id, Credential.provider == provider
        )
    )
    db.execute(delete(CacheEntry).where(CacheEntry.workspace_id == workspace_id))
    db.execute(delete(SemanticEntry).where(SemanticEntry.workspace_id == workspace_id))
    audit(db, workspace_id, who, "provider.deleted:" + provider)
    db.commit()


@router.get("/api/provider-types")
def provider_types():
    return ["ollama", *providers.endpoints()]


@router.post("/api/workspaces/{workspace_id}/providers/{provider}/probe")
async def probe(
    workspace_id: str, provider: str, who=Depends(identity), db=Depends(get_db)
):
    membership(workspace_id, who, db, admin=True)
    if provider != "ollama" and provider not in providers.endpoints():
        raise HTTPException(404, "Provider not configured")
    base, key = providers.connection(
        providers.Model("", provider, ""), workspace_id, db
    )
    return await providers.probe(base, key)


@router.delete("/api/workspaces/{workspace_id}/cache", status_code=204)
def purge(workspace_id: str, who=Depends(identity), db=Depends(get_db)):
    membership(workspace_id, who, db, admin=True)
    db.execute(delete(CacheEntry).where(CacheEntry.workspace_id == workspace_id))
    db.execute(delete(SemanticEntry).where(SemanticEntry.workspace_id == workspace_id))
    audit(db, workspace_id, who, "cache.purged")
    db.commit()


@router.get("/api/workspaces/{workspace_id}/analytics")
def analytics(workspace_id: str, who=Depends(identity), db=Depends(get_db)):
    import numpy as np

    membership(workspace_id, who, db)
    rows = db.scalars(
        select(RequestLog)
        .where(RequestLog.workspace_id == workspace_id)
        .order_by(RequestLog.created_at.desc())
        .limit(10000)
    ).all()
    latency = [r.latency_ms for r in rows]
    daily = {}
    for r in rows:
        day = r.created_at.date().isoformat()
        d = daily.setdefault(day, {"requests": 0, "cost_micros": 0, "tokens": 0})
        d["requests"] += 1
        d["cost_micros"] += r.cost_micros
        d["tokens"] += r.input_tokens + r.output_tokens
    w = db.get(Workspace, workspace_id)
    return {
        "sample_size": len(rows),
        "window": "latest 10000 requests",
        "latency": {
            f"p{q}": round(float(np.percentile(latency, q)), 2) if latency else None
            for q in (50, 95, 99)
        },
        "successes": sum(r.status == "success" for r in rows),
        "cache_hits": sum(r.cached for r in rows),
        "semantic_hits": sum("semantic_hit" in r.explanation for r in rows),
        "semantic_misses": sum("semantic_miss" in r.explanation for r in rows),
        "daily": [{"day": k, **v} for k, v in sorted(daily.items())],
        "budget_alert": (w.spent_micros + w.reserved_micros) >= w.budget_micros * 0.8,
        "uncertain_requests": db.scalar(
            select(func.count())
            .select_from(Reservation)
            .where(
                Reservation.workspace_id == workspace_id,
                Reservation.state == "uncertain",
            )
        ),
    }


class FeedbackInput(BaseModel):
    quality: float = Field(ge=0, le=1)


@router.post("/api/workspaces/{workspace_id}/requests/{request_id}/feedback")
def feedback(
    workspace_id: str,
    request_id: str,
    body: FeedbackInput,
    who=Depends(identity),
    db=Depends(get_db),
):
    membership(workspace_id, who, db, admin=True)
    row = db.get(RequestLog, request_id)
    if not row or row.workspace_id != workspace_id:
        raise HTTPException(404, "Request not found")
    db.merge(
        Feedback(
            request_id=request_id,
            workspace_id=workspace_id,
            quality=body.quality,
            approved=True,
        )
    )
    audit(db, workspace_id, who, "feedback.approved:" + request_id)
    db.commit()
    return {
        "approved": True,
        "learning": "Review approved labels, add corresponding prompts to a dataset, and explicitly retrain; no online weight changes",
    }


def superadmin(who, db):
    if not db.get(User, who.user_id).is_admin:
        raise HTTPException(403, "Platform administrator access required")
    from .models import OperatorFactor

    factor = db.get(OperatorFactor, who.user_id)
    if factor and factor.session_digest != who.token_digest:
        raise HTTPException(403, "Authenticator code required")
    if not factor and settings().environment == "production":
        raise HTTPException(403, "Operator must enroll an authenticator from the CLI")


@router.get("/api/admin")
def admin(who=Depends(identity), db=Depends(get_db)):
    superadmin(who, db)
    return {
        "users": [
            {"id": u.id, "email": u.email} for u in db.scalars(select(User).limit(100))
        ],
        "workspaces": [
            {
                "id": w.id,
                "name": w.name,
                "spent_micros": w.spent_micros,
                "budget_micros": w.budget_micros,
            }
            for w in db.scalars(select(Workspace).limit(100))
        ],
        "pending_reservations": db.scalar(
            select(func.count())
            .select_from(Reservation)
            .where(Reservation.state == "pending")
        ),
        "providers": list(providers.endpoints()),
        "training_jobs": db.scalar(
            select(func.count())
            .select_from(RoutingArtifact)
            .where(RoutingArtifact.status.in_(["queued", "training"]))
        ),
    }


@router.post("/api/admin/reconcile")
def reconcile(who=Depends(identity), db=Depends(get_db)):
    superadmin(who, db)
    from .ledger import reconcile

    from .models import OperatorEvent

    db.add(
        OperatorEvent(
            actor=who.user_id,
            action="reconcile",
            kind="platform",
            target="reservations",
        )
    )
    return {"reconciled": reconcile(db)}
