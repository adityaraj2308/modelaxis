"""Offline multi-target regression with safe JSON artifacts and group-held-out evaluation."""

import hashlib
import hmac
import json
import re
import time
import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.linear_model import Ridge
from sqlalchemy import select
from fastapi import HTTPException
from .config import settings
from .models import RoutingArtifact, RoutingPolicy, RequestLog

DIM = 136
CATEGORIES = (
    "programming",
    "math",
    "extraction",
    "classification",
    "summarization",
    "reasoning",
    "general",
)
VECTORIZER = HashingVectorizer(n_features=128, alternate_sign=False, ngram_range=(1, 2))


def describe(prompt):
    p = prompt.lower()
    category = next(
        (
            c
            for c, words in [
                ("programming", ("code", "python", "function", "debug")),
                ("math", ("calculate", "sum", "multiply", "integer", " + ")),
                ("extraction", ("extract", "json", "fields")),
                ("classification", ("classify", "sentiment", "label")),
                ("summarization", ("summarize", "summary")),
                ("reasoning", ("reason", "logic", "therefore")),
            ]
            if any(w in p for w in words)
        ),
        "general",
    )
    complexity = min(
        1.0,
        len(prompt.split()) / 250
        + prompt.count("\n") / 50
        + len(re.findall(r"\d+", prompt)) / 100,
    )
    return category, complexity


def features(prompts):
    lexical = VECTORIZER.transform(prompts).toarray()
    extra = []
    for p in prompts:
        category, complexity = describe(p)
        extra.append([float(category == c) for c in CATEGORIES] + [complexity])
    return np.hstack([lexical, np.array(extra)])


def group_key(row):
    # Numeric/entity substitutions cannot place template variants on opposite sides.
    canonical = re.sub(r"\b\d+(?:\.\d+)?\b", "#", row["prompt"].lower())
    canonical = re.sub(r'"[^"]*"|\x27[^\x27]*\x27', "<quoted>", canonical)
    return re.sub(r"\s+", " ", canonical).strip()


def split_rows(rows):
    canonical = sorted({group_key(r) for r in rows})
    parent = {g: g for g in canonical}

    def root(g):
        while parent[g] != g:
            parent[g] = parent[parent[g]]
            g = parent[g]
        return g

    def union(a, b):
        a, b = root(a), root(b)
        if a != b:
            parent[max(a, b)] = min(a, b)

    families = {}
    for row in rows:
        if row.get("group_id"):
            key = row["group_id"]
            g = group_key(row)
            if key in families:
                union(g, families[key])
            families[key] = g
    tokens = {g: set(re.findall(r"[a-z#]+", g)) for g in canonical}
    for i, g in enumerate(canonical):
        for other in canonical[:i]:
            left, right = tokens[g], tokens[other]
            if len(left | right) > 0 and len(left & right) / len(left | right) >= 0.9:
                union(g, other)
    groups = sorted(
        {root(g) for g in canonical},
        key=lambda x: hashlib.sha256(("42:" + x).encode()).hexdigest(),
    )
    if len(groups) < 5:
        raise ValueError(
            "Training needs at least five independent prompt families; near-duplicate templates count as one"
        )
    a = max(1, int(len(groups) * 0.6))
    b = max(a + 1, int(len(groups) * 0.8))
    mapping = {
        g: ("train" if i < a else "validation" if i < b else "test")
        for i, g in enumerate(groups)
    }
    return {
        name: [r for r in rows if mapping[root(group_key(r))] == name]
        for name in ("train", "validation", "test")
    }


def train_legacy(rows):
    started = time.perf_counter()
    parts = split_rows(rows)
    models = {}
    for name in sorted({r["model"] for r in rows}):
        tr = [r for r in parts["train"] if r["model"] == name]
        va = [r for r in parts["validation"] if r["model"] == name]
        if len(tr) < 3 or not va:
            continue
        x = features([r["prompt"] for r in tr])
        xv = features([r["prompt"] for r in va])
        y = np.array(
            [
                [r["quality"], np.log1p(r["cost_micros"]), np.log1p(r["latency_ms"])]
                for r in tr
            ]
        )
        yv = np.array([r["quality"] for r in va])
        candidates = []
        for alpha in (0.1, 1.0, 10.0):
            estimator = Ridge(alpha=alpha).fit(x, y)
            prediction = np.clip(estimator.predict(xv)[:, 0], 0, 1)
            candidates.append(
                (float(np.mean(np.abs(prediction - yv))), alpha, estimator, prediction)
            )
        mae, alpha, estimator, prediction = min(candidates, key=lambda v: v[0])
        residual = float(np.quantile(np.maximum(prediction - yv, 0), 0.9))
        models[name] = {
            "coefficients": estimator.coef_.tolist(),
            "intercept": estimator.intercept_.tolist(),
            "quality_margin": residual,
            "validation_mae": mae,
            "alpha": alpha,
            "training_rows": len(tr),
        }
    if not models:
        raise ValueError("No model has sufficient training and validation observations")
    payload = {
        "schema": 1,
        "feature_version": "word-hash-128-category-complexity-v1",
        "dimension": DIM,
        "models": models,
    }
    metrics = benchmark(payload, parts["test"])
    return payload, {
        "split": {k: len(v) for k, v in parts.items()},
        "groups": {k: len({group_key(r) for r in v}) for k, v in parts.items()},
        "seed": 42,
        "training_ms": round((time.perf_counter() - started) * 1000, 2),
        "test": metrics,
        "dataset_sha256": hashlib.sha256(
            json.dumps(rows, sort_keys=True).encode()
        ).hexdigest(),
        "algorithm": "Multi-output Ridge; validation-selected regularization; conservative quality residual margin",
    }


def train(rows):
    if any(r.get("partition") for r in rows):
        from .calibration import train as calibrated_train

        payload, metadata = calibrated_train(rows)
        metadata["test"] = benchmark(
            payload, [r for r in rows if r.get("partition") == "test"]
        )
        return payload, metadata
    return train_legacy(rows)


def signing_key():
    key = settings().artifact_signing_key or settings().encryption_key
    if not key:
        raise ValueError(
            "Configure ARTIFACT_SIGNING_KEY or ENCRYPTION_KEY before training"
        )
    return key.encode()


def sign(payload):
    return hmac.new(
        signing_key(),
        json.dumps(
            payload, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode(),
        hashlib.sha256,
    ).hexdigest()


def validate(payload, signature):
    if not hmac.compare_digest(sign(payload), signature):
        raise ValueError("Routing artifact signature mismatch")
    if (
        payload.get("schema") not in (1, 2)
        or payload.get("feature_version") != "word-hash-128-category-complexity-v1"
        or payload.get("dimension") != DIM
        or not 0 < len(payload.get("models", {})) <= 100
    ):
        raise ValueError("Unsupported artifact schema")
    for model in payload["models"].values():
        coef = np.asarray(model["coefficients"], dtype=float)
        intercept = np.asarray(model["intercept"], dtype=float)
        if (
            coef.shape != (3, DIM)
            or intercept.shape != (3,)
            or not np.isfinite(coef).all()
            or not np.isfinite(intercept).all()
            or np.max(np.abs(coef)) > 1e6
            or np.max(np.abs(intercept)) > 1e6
            or not 0 <= model.get("quality_margin", -1) <= 1
        ):
            raise ValueError("Invalid routing coefficients")
    if payload.get("schema") == 2:
        from .calibration import validate as validate_calibration

        validate_calibration(payload)
    return payload


def predict(payload, prompt):
    x = features([prompt])[0]
    result = []
    for name, m in payload["models"].items():
        q, c, l = np.asarray(m["coefficients"]) @ x + np.asarray(m["intercept"])
        quality = float(np.clip(q, 0, 1))
        lower = float(np.clip(q - m["quality_margin"], 0, 1))
        if payload.get("schema") == 2:
            from .calibration import task_type, task_v3, task_final

            task = (
                task_final(prompt)
                if payload.get("task_version") == 4
                else task_v3(prompt)
                if payload.get("task_version") == 3
                else task_type(prompt)
            )

            bucket = m["quality_buckets"].get(task, m["quality_default"])
            quality, lower = bucket["quality"], bucket["quality_lower"]
        result.append(
            {
                "model": name,
                "quality": quality,
                "quality_lower": lower,
                **(
                    {
                        "task_family": task,
                        "gate": bucket.get("gate"),
                        "fit_families": bucket.get("fit_families"),
                        "calibration_mean": bucket.get("calibration_mean"),
                        "independent_families": bucket["independent_families"],
                        "estimator": bucket.get("method", "task-beta-v2"),
                    }
                    if payload.get("schema") == 2
                    else {}
                ),
                "cost_micros": float(np.expm1(np.clip(c, 0, 30))),
                "latency_ms": float(np.expm1(np.clip(l, 0, 20))),
            }
        )
    return result


class Abstention(ValueError):
    """A valid decision where every available candidate missed a constraint."""

    def __init__(self, details):
        self.details = details
        super().__init__(
            "No model meets the conservative quality, cost, and latency constraints"
        )


def select_model(
    payload,
    prompt,
    minimum=0.7,
    preferences=None,
    reliability=None,
    available=None,
    strategy="adaptive",
    seed=42,
    limits=None,
):
    preferences = preferences or {}
    reliability = reliability or {}
    scores = predict(payload, prompt)
    limits = limits or {}
    if available is not None:
        scores = [s for s in scores if s["model"] in available]
    for s in scores:
        s["reliability"] = reliability.get(s["model"], 0.95)
    scores = [
        s
        for s in scores
        if (not preferences.get("local_only") or s["model"].startswith("ollama/"))
        and s["reliability"] >= preferences.get("minimum_reliability", 0)
    ]
    if not scores:
        raise ValueError("No available model satisfies privacy/reliability constraints")
    if strategy == "adaptive":
        for score in scores:
            score["reasons"] = (
                list(limits.get(score["model"], []))
                + ([score["gate"]] if score.get("gate") else [])
                + [
                    reason
                    for reason, missed in (
                        ("Quality bound below floor", score["quality_lower"] < minimum),
                        (
                            "Cost limit exceeded",
                            score["cost_micros"]
                            > preferences.get("max_cost_micros", 1e12),
                        ),
                        (
                            "Latency limit exceeded",
                            score["latency_ms"]
                            > preferences.get("max_latency_ms", 1e9),
                        ),
                    )
                    if missed
                ]
            )
        eligible = [s for s in scores if not s["reasons"]]
        if not eligible:
            category, complexity = describe(prompt)
            raise Abstention(
                dict(
                    category=category,
                    complexity=complexity,
                    quality_floor=minimum,
                    candidates=scores,
                )
            )
        max_cost = max(1, max(s["cost_micros"] for s in eligible))
        max_latency = max(1, max(s["latency_ms"] for s in eligible))
        for s in eligible:
            s["objective"] = (
                preferences.get("cost_weight", 0.5) * s["cost_micros"] / max_cost
                + preferences.get("latency_weight", 0.3) * s["latency_ms"] / max_latency
                + preferences.get("reliability_weight", 0.2) * (1 - s["reliability"])
            )
        # Prices may all be zero. Preserve quality as the tie breaker.
        mode = preferences.get("policy", "balanced")
        for s in eligible:
            if payload.get("task_version") == 4:
                s["objective"] += preferences.get("quality_weight", 1.0) * (
                    1 - s["quality_lower"]
                )
        primary = {
            "quality": lambda s: -s["quality_lower"],
            "latency": lambda s: s["latency_ms"],
            "cost": lambda s: s["cost_micros"],
            "balanced": lambda s: s["objective"],
        }[mode]
        best = min(
            eligible,
            key=lambda s: (primary(s), -s["quality"], s["objective"], s["model"]),
        )
    elif strategy == "random":
        best = scores[
            int(hashlib.sha256(f"{seed}:{prompt}".encode()).hexdigest(), 16)
            % len(scores)
        ]
    elif strategy == "cheap":
        best = min(scores, key=lambda s: s["cost_micros"])
    elif strategy == "fast":
        best = min(scores, key=lambda s: s["latency_ms"])
    elif strategy == "quality":
        best = max(scores, key=lambda s: s["quality"])
    else:
        best = (
            max(scores, key=lambda s: s["quality"])
            if describe(prompt)[0] in ("math", "programming", "reasoning")
            else min(scores, key=lambda s: s["cost_micros"])
        )
    category, complexity = describe(prompt)
    return best["model"], {
        "strategy": strategy,
        "policy": preferences.get("policy", "balanced"),
        "category": category,
        "complexity": complexity,
        "quality_floor": minimum,
        "selected": best,
        "candidates": scores,
        "warning": payload.get(
            "quality_semantics",
            "Empirical predictions, not guaranteed quality or latency",
        ),
    }


def benchmark(payload, rows):
    report = {}
    prompts = sorted({r["prompt"] for r in rows})
    for strategy in ("adaptive", "random", "cheap", "fast", "quality", "rule"):
        chosen = []
        timings = []
        abstained = 0
        for prompt in prompts:
            obs = {r["model"]: r for r in rows if r["prompt"] == prompt}
            t = time.perf_counter()
            try:
                model, _ = select_model(
                    payload, prompt, available=set(obs), strategy=strategy
                )
                chosen.append(obs[model])
            except ValueError:
                abstained += 1
            timings.append((time.perf_counter() - t) * 1000)
        latency = [r["latency_ms"] for r in chosen]
        report[strategy] = {
            "samples": len(chosen),
            "abstained": abstained,
            "coverage": len(chosen) / max(1, len(prompts)),
            "quality": float(np.mean([r["quality"] for r in chosen]))
            if chosen
            else None,
            "quality_satisfaction": float(
                np.mean([r["quality"] >= 0.7 for r in chosen])
            )
            if chosen
            else None,
            "cost_micros": float(np.mean([r["cost_micros"] for r in chosen]))
            if chosen
            else None,
            "latency_ms": float(np.mean(latency)) if latency else None,
            "latency_percentiles": {
                f"p{q}": float(np.percentile(latency, q)) if latency else None
                for q in (50, 95, 99)
            },
            "decision_ms": float(np.mean(timings)) if timings else 0,
        }
    return report


def route(db, workspace, prompt, minimum, models, input_bound=0, max_tokens=0):
    policy = db.get(RoutingPolicy, workspace)
    if not policy or not policy.active_artifact:
        raise ValueError(
            "Cold start: train and activate a routing version in Intelligence Studio, or select a model explicitly"
        )
    artifact = db.get(RoutingArtifact, policy.active_artifact)
    if not artifact or artifact.workspace_id != workspace or artifact.status != "ready":
        raise ValueError("Active routing artifact unavailable")
    payload = validate(artifact.payload, artifact.signature)
    logs = db.execute(
        select(RequestLog.model, RequestLog.status, RequestLog.cached)
        .where(RequestLog.workspace_id == workspace)
        .order_by(RequestLog.created_at.desc())
        .limit(500)
    ).all()
    reliability = {}
    for name in models:
        subset = [r for r in logs if r.model == name and not r.cached]
        reliability[name] = (sum(r.status == "success" for r in subset) + 19) / (
            len(subset) + 20
        )
    from . import providers

    from .models import Workspace

    tenant = db.get(Workspace, workspace)
    remaining = tenant.budget_micros - tenant.spent_micros - tenant.reserved_micros
    limits = {}
    available = set()
    for name, model in models.items():
        try:
            base, key = providers.connection(model, workspace, db)
            providers.circuit(base, key, model=model.name)
            available.add(name)
            if model.context_length and input_bound + max_tokens > model.context_length:
                limits.setdefault(name, []).append(
                    "Estimated context exceeds configured window"
                )
            if (
                input_bound * model.input_micros + max_tokens * model.output_micros
                > remaining
            ):
                limits.setdefault(name, []).append(
                    "Reservation exceeds remaining budget"
                )
        except (providers.ProviderError, HTTPException):
            continue
    try:
        chosen, explanation = select_model(
            payload,
            prompt,
            max(minimum, policy.preferences.get("minimum_quality", 0)),
            policy.preferences,
            reliability,
            available,
            limits=limits,
        )
    except Abstention as exc:
        exc.details["artifact_version"] = artifact.id
        raise
    explanation["artifact_version"] = artifact.id
    return chosen, explanation
