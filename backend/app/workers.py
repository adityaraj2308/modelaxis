import os
from sqlalchemy import update
from sqlalchemy.exc import OperationalError
from celery import Celery
from .config import settings
from .db import Session
from .models import Experiment, Dataset
from .routing import evaluate

celery = Celery("modelaxis", broker=settings().redis_url or "redis://localhost:6379/0")
celery.conf.update(
    task_default_queue=os.getenv("CELERY_QUEUE", "celery"),
    worker_enable_remote_control=os.getenv("CELERY_REMOTE_CONTROL", "1") != "0",
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_reject_on_worker_lost=True,
    task_time_limit=600,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "reconcile-reservations": {"task": "app.workers.maintenance", "schedule": 60.0}
    },
)


@celery.task
def run_experiment(experiment_id):
    with Session() as db:
        experiment = db.get(Experiment, experiment_id)
        if not experiment or experiment.status == "completed":
            return
        experiment.status = "running"
        db.commit()
        try:
            dataset = db.get(Dataset, experiment.dataset_id)
            if dataset.workspace_id != experiment.workspace_id:
                raise ValueError("Dataset workspace mismatch")
            experiment.result = evaluate(dataset.rows)
            experiment.status = "completed"
        except Exception as exc:
            experiment.result = {
                "error": str(exc)
                if isinstance(exc, ValueError)
                else "Evaluation failed"
            }
            experiment.status = "failed"
        db.commit()


@celery.task(
    autoretry_for=(ConnectionError, OperationalError), retry_backoff=True, max_retries=3
)
def train_router(artifact_id):
    from .models import RoutingArtifact
    from .intelligence import train, sign

    with Session() as db:
        # Redelivery may restart training, but can never overwrite a ready
        # artifact. Release the connection before CPU-bound fitting.
        claim = db.execute(
            update(RoutingArtifact)
            .where(RoutingArtifact.id == artifact_id, RoutingArtifact.status != "ready")
            .values(status="training")
        )
        if not claim.rowcount:
            return
        artifact = db.get(RoutingArtifact, artifact_id)
        dataset = db.get(Dataset, artifact.dataset_id)
        rows = (
            dataset.rows
            if dataset and dataset.workspace_id == artifact.workspace_id
            else None
        )
        db.commit()
    try:
        if rows is None:
            raise ValueError("Dataset workspace mismatch")
        payload, metadata = train(rows)
        values = dict(
            status="ready",
            payload=payload,
            signature=sign(payload),
            metadata_json=metadata,
        )
    except Exception as exc:
        values = dict(
            status="failed",
            metadata_json={
                "error": str(exc) if isinstance(exc, ValueError) else "Training failed"
            },
        )
    with Session.begin() as db:
        db.execute(
            update(RoutingArtifact)
            .where(RoutingArtifact.id == artifact_id, RoutingArtifact.status != "ready")
            .values(**values)
        )


@celery.task
def maintenance():
    from sqlalchemy import delete
    from .ledger import reconcile
    from .models import CacheEntry, SemanticEntry
    from .db import now

    with Session() as db:
        count = reconcile(db)
        db.execute(delete(CacheEntry).where(CacheEntry.expires_at < now()))
        db.execute(delete(SemanticEntry).where(SemanticEntry.expires_at < now()))
        db.commit()
        return {"reconciled": count}
