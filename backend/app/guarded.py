"""Reviewed profiles ship with the image. Operator registration alone cannot qualify a model."""

import hashlib
import json
from pathlib import Path
import httpx
from fastapi import HTTPException
from sqlalchemy import select
from .config import settings
from .instructions import binary_request, choose_reviewed
from .models import Credential, Workspace
from . import providers, decision, quality

DATA = Path(__file__).with_name("approved.json").read_bytes()
VERSION = hashlib.sha256(DATA).hexdigest()
if VERSION != "10f5297244d4233160709275996e6d4498953f340c4a1e3a347e70b5d53743ae":
    raise RuntimeError("Reviewed capability registry digest mismatch")
PROFILES = json.loads(DATA)
BINARY_ENABLED = True


def qualified_tasks(rec):
    return [
        t
        for t, (wins, n) in rec["tasks"].items()
        if rec["qualified"]
        and n >= 30
        and 0 <= wins <= n
        and decision.lower(wins, n) >= 0.70
        and (t != "binary" or BINARY_ENABLED)
    ]


def status():
    return [
        dict(
            version=VERSION[:12],
            model=name,
            state=", ".join(qualified_tasks(rec)) or "Excluded",
            samples=sum(pair[1] for pair in rec["tasks"].values()),
            median_ms=round(rec["median_ms"]),
        )
        for name, rec in PROFILES.items()
    ]


async def available(models):
    cfg = settings()
    versions = {}
    if any(m.local and name in PROFILES for name, m in models.items()):
        try:
            async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
                response = await client.get(
                    cfg.ollama_url.rstrip("/").removesuffix("/v1") + "/api/tags"
                )
                response.raise_for_status()
                versions = {
                    "ollama/" + m["name"]: m["digest"]
                    for m in response.json()["models"]
                }
        except (httpx.HTTPError, TypeError, KeyError, ValueError):
            versions = {"": "local-unavailable"}
    # External version assertions are operator managed. Never override local digests.
    try:
        external = json.loads(cfg.quality_provider_versions)
        if not isinstance(external, dict):
            raise ValueError
        for name, version in external.items():
            if name in models and not models[name].local:
                versions[name] = version
    except ValueError as exc:
        raise HTTPException(503, "Invalid provider version configuration") from exc
    return versions


async def choose(db, wid, models, body, prefs, bound):
    msgs = [m.model_dump() for m in body.messages]
    task = "binary" if BINARY_ENABLED and binary_request(msgs) else "general"
    private = body.privacy == "private" or prefs.get("local_only", False)
    profiles = {
        k: dict(
            v,
            p95_ms=v["binary_ms"][1]
            if task == "binary" and v.get("binary_ms")
            else v["p95_ms"],
        )
        for k, v in PROFILES.items()
        if task in qualified_tasks(v)
    }
    db.rollback()
    versions = await available(models)
    keys = set(
        db.scalars(select(Credential.provider).where(Credential.workspace_id == wid))
    )
    ws = db.get(Workspace, wid)
    remaining = max(0, ws.budget_micros - ws.spent_micros - ws.reserved_micros)
    pool = quality.eligible(
        {"models": profiles},
        models,
        versions,
        keys,
        set(models),
        private,
        body.stream,
        bound,
        min(remaining, prefs.get("max_cost_micros", 1e9)),
        prefs.get("max_latency_ms", 120000),
    )
    interrupted = "" in versions
    for name in list(pool):
        model = models[name]
        try:
            providers.circuit(*providers.connection(model, wid, db), model=model.name)
        except providers.ProviderError:
            interrupted = True
            pool.pop(name)
    if not pool and interrupted:
        raise HTTPException(503, "Qualified provider temporarily unavailable")
    if not pool:
        raise HTTPException(
            422,
            "No available qualified model meets the request and workspace constraints",
        )
    preference = body.preference or prefs.get("policy", "balanced")
    if task == "binary":
        result = choose_reviewed(msgs, profiles, pool, preference)
    else:
        result = decision.rank([{"content": "general"}], profiles, pool, preference)
    result.update(
        task=task,
        profile=VERSION[:12],
        private=private,
        selected=result["order"][0],
        eligible=len(pool),
    )
    if len(pool) == 1:
        result["rationale"] = (
            "Only one qualified option survived capability, version and workspace checks"
        )
    return result
