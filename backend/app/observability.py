import hmac
import json
import logging
import time
import uuid
from fastapi import APIRouter, HTTPException, Request, Depends
from fastapi.responses import Response
from prometheus_client import (
    Counter,
    Histogram,
    Gauge,
    generate_latest,
    CONTENT_TYPE_LATEST,
)
from sqlalchemy import select, func, text
from .config import settings
from .db import get_db
from .models import RequestLog, Reservation, RoutingArtifact

REQUESTS = Counter(
    "modelaxis_requests_total", "HTTP requests", ["route", "method", "status"]
)
LATENCY = Histogram(
    "modelaxis_request_seconds",
    "HTTP response duration",
    ["route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30, 90),
)
TOKENS = Gauge("modelaxis_tokens_total", "Durable token ledger total")
COST = Gauge("modelaxis_cost_micros_total", "Durable configured-rate cost ledger")
CACHE = Gauge("modelaxis_cache_hits_total", "Durable cache hits")
PENDING = Gauge("modelaxis_pending_reservations", "In-flight budget reservations")
JOBS = Gauge("modelaxis_training_jobs", "Training jobs", ["state"])
logger = logging.getLogger("modelaxis.requests")
logger.setLevel(logging.INFO)
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())
logger.propagate = False
MODEL_USAGE = Gauge(
    "modelaxis_model_requests",
    "Durable requests by configured model and outcome",
    ["model", "status"],
)


class RequestControls:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        limit = settings().max_body_bytes
        try:
            declared = int(headers.get(b"content-length", b"0"))
        except ValueError:
            declared = limit + 1
        if declared > limit:
            await send(
                {
                    "type": "http.response.start",
                    "status": 413,
                    "headers": [(b"content-type", b"application/json")],
                }
            )
            await send(
                {
                    "type": "http.response.body",
                    "body": b'{"detail":"Request body too large"}',
                }
            )
            return
        # Buffer bounded request bytes once, including chunked transfers, before framework parsing.
        messages = []
        size = 0
        while True:
            message = await receive()
            size += len(message.get("body", b""))
            messages.append(message)
            if size > limit:
                await send(
                    {
                        "type": "http.response.start",
                        "status": 413,
                        "headers": [(b"content-type", b"application/json")],
                    }
                )
                await send(
                    {
                        "type": "http.response.body",
                        "body": b'{"detail":"Request body too large"}',
                    }
                )
                return
            if message["type"] == "http.disconnect" or not message.get(
                "more_body", False
            ):
                break

        async def bounded_receive():
            return messages.pop(0) if messages else await receive()

        correlation = uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = correlation
        started = time.perf_counter()
        status = 500

        async def response_send(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message.setdefault("headers", []).append(
                    (b"x-correlation-id", correlation.encode())
                )
            await send(message)

        try:
            await self.app(scope, bounded_receive, response_send)
        finally:
            route = getattr(scope.get("route"), "path", "unmatched")
            duration = time.perf_counter() - started
            REQUESTS.labels(route, scope["method"], str(status)).inc()
            LATENCY.labels(route).observe(duration)
            logger.info(
                json.dumps(
                    {
                        "event": "http_request",
                        "request_id": correlation,
                        "route": route,
                        "method": scope["method"],
                        "status": status,
                        "duration_ms": round(duration * 1000, 2),
                    }
                )
            )


router = APIRouter()


@router.get("/health/live")
def live():
    return {"status": "alive"}


@router.get("/health/ready")
def ready(db=Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        if settings().redis_url:
            from redis import Redis

            Redis.from_url(settings().redis_url, socket_timeout=2).ping()
    except Exception:
        raise HTTPException(503, "Dependency unavailable")
    return {
        "database": "ready",
        "redis": "ready" if settings().redis_url else "native development fallback",
    }


@router.get("/metrics", include_in_schema=False)
def metrics(request: Request, db=Depends(get_db)):
    token = settings().metrics_token
    if not token or not hmac.compare_digest(
        request.headers.get("authorization", ""), "Bearer " + token
    ):
        raise HTTPException(401, "Metrics token required")
    tokens, cost, hits = db.execute(
        select(
            func.coalesce(
                func.sum(RequestLog.input_tokens + RequestLog.output_tokens), 0
            ),
            func.coalesce(func.sum(RequestLog.cost_micros), 0),
            func.count().filter(RequestLog.cached == True),
        )
    ).one()
    TOKENS.set(tokens)
    for model, status, count in db.execute(
        select(RequestLog.model, RequestLog.status, func.count()).group_by(
            RequestLog.model, RequestLog.status
        )
    ):
        MODEL_USAGE.labels(model, status).set(count)
    COST.set(cost)
    CACHE.set(hits)
    PENDING.set(
        db.scalar(
            select(func.count())
            .select_from(Reservation)
            .where(Reservation.state == "pending")
        )
    )
    for state in ("queued", "training", "ready", "failed"):
        JOBS.labels(state).set(
            db.scalar(
                select(func.count())
                .select_from(RoutingArtifact)
                .where(RoutingArtifact.status == state)
            )
        )
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
