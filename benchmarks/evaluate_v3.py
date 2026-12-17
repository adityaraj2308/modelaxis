"""Freeze estimators before evaluating the locked, family-held-out test set.

Run after collect_v3.py. No test outcomes participate in estimator selection.
All strategy decisions use the same frozen predictions and candidate pool.
"""

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.linear_model import Ridge

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app import calibration, intelligence


def legacy_fixed(parts):
    """Residual-margin ablation with identical fixed partitions and candidates."""
    models = {}
    for name in sorted({r["model"] for r in parts["train"]}):
        tr, va, ca = [
            [r for r in parts[p] if r["model"] == name]
            for p in ("train", "validation", "calibration")
        ]
        x = intelligence.features([r["prompt"] for r in tr])
        y = np.array(
            [
                [r["quality"], np.log1p(r["cost_micros"]), np.log1p(r["latency_ms"])]
                for r in tr
            ]
        )
        xv = intelligence.features([r["prompt"] for r in va])
        candidates = []
        for alpha in (0.1, 1.0, 10.0):
            fit = Ridge(alpha=alpha).fit(x, y)
            error = float(
                np.mean(
                    np.abs(
                        np.clip(fit.predict(xv)[:, 0], 0, 1)
                        - [r["quality"] for r in va]
                    )
                )
            )
            candidates.append((error, alpha, fit))
        error, alpha, fit = min(candidates, key=lambda item: item[0])
        residual = np.maximum(
            np.clip(
                fit.predict(intelligence.features([r["prompt"] for r in ca]))[:, 0],
                0,
                1,
            )
            - [r["quality"] for r in ca],
            0,
        )
        models[name] = dict(
            coefficients=fit.coef_.tolist(),
            intercept=fit.intercept_.tolist(),
            quality_margin=float(np.quantile(residual, 0.9)),
            alpha=alpha,
            validation_mae=error,
            training_rows=len(tr),
        )
    return dict(
        schema=1,
        feature_version="word-hash-128-category-complexity-v1",
        dimension=intelligence.DIM,
        models=models,
    )


def evaluate(payload, rows, thresholds):
    decisions = []
    report = []
    prompts = sorted({r["prompt"] for r in rows})
    predictions = []
    for prompt in prompts:
        observations = {r["model"]: r for r in rows if r["prompt"] == prompt}
        for p in intelligence.predict(payload, prompt):
            actual = observations[p["model"]]
            predictions.append(
                dict(
                    prompt_id=actual["prompt_id"],
                    group_id=actual["group_id"],
                    category=actual["category"],
                    **p,
                    actual_quality=actual["quality"],
                )
            )
    for floor in thresholds:
        for strategy in ("adaptive", "random", "cheap", "fast", "quality", "rule"):
            selected, durations = [], []
            for prompt in prompts:
                observations = {r["model"]: r for r in rows if r["prompt"] == prompt}
                first = next(iter(observations.values()))
                start = time.perf_counter()
                try:
                    model, why = intelligence.select_model(
                        payload,
                        prompt,
                        minimum=floor,
                        available=set(observations),
                        strategy=strategy,
                    )
                    actual = observations[model]
                    record = dict(
                        floor=floor,
                        strategy=strategy,
                        prompt_id=first["prompt_id"],
                        group_id=first["group_id"],
                        category=first["category"],
                        model=model,
                        quality=actual["quality"],
                        latency_ms=actual["latency_ms"],
                        cost_micros=actual["cost_micros"],
                        predicted_quality=why["selected"]["quality"],
                        quality_lower=why["selected"]["quality_lower"],
                    )
                    selected.append(record)
                except ValueError as error:
                    record = dict(
                        floor=floor,
                        strategy=strategy,
                        prompt_id=first["prompt_id"],
                        model=None,
                        reason=str(error),
                    )
                record["decision_ms"] = (time.perf_counter() - start) * 1000
                durations.append(record["decision_ms"])
                decisions.append(record)
            quality = [r["quality"] for r in selected]
            latency = [r["latency_ms"] for r in selected]
            mean = lambda values: float(np.mean(values)) if len(values) else None
            report.append(
                dict(
                    floor=floor,
                    strategy=strategy,
                    offered=len(prompts),
                    selected=len(selected),
                    abstained=len(prompts) - len(selected),
                    coverage=len(selected) / len(prompts),
                    mean_quality=mean(quality),
                    task_success_rate=mean([q == 1 for q in quality]),
                    quality_satisfaction=mean([q >= floor for q in quality]),
                    constraint_violation_rate=mean([q < floor for q in quality]),
                    successful_requests_per_offered=sum(q >= floor for q in quality)
                    / len(prompts),
                    cost_micros=mean([r["cost_micros"] for r in selected]),
                    latency_ms=mean(latency),
                    latency_percentiles={
                        f"p{q}": float(np.percentile(latency, q)) if latency else None
                        for q in (50, 95, 99)
                    },
                    decision_ms=mean(durations),
                    decision_p95_ms=float(np.percentile(durations, 95)),
                )
            )
    errors = {}
    for model in payload["models"]:
        subset = [r for r in predictions if r["model"] == model]
        residual = np.array([r["quality"] - r["actual_quality"] for r in subset])
        errors[model] = dict(
            samples=len(subset),
            mae=float(np.mean(np.abs(residual))),
            rmse=float(np.sqrt(np.mean(residual**2))),
            bias=float(np.mean(residual)),
            mean_actual_quality=float(np.mean([r["actual_quality"] for r in subset])),
            mean_predicted_quality=float(np.mean([r["quality"] for r in subset])),
            mean_lower_bound=float(np.mean([r["quality_lower"] for r in subset])),
        )
    return dict(
        metrics=report,
        prediction_error=errors,
        predictions=predictions,
        decisions=decisions,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads((args.evidence / "manifest.json").read_text())
    rows = [
        json.loads(line)
        for line in (args.evidence / "observations.jsonl").read_text().splitlines()
    ]
    expected = sum(manifest["sample_counts"].values()) * len(manifest["models"])
    assert len(rows) == expected and all(r["status"] == 200 for r in rows), (
        "Complete successful observations required; do not silently discard failures"
    )
    assert len({(r["prompt_id"], r["model"]) for r in rows}) == expected
    # Replace test outcomes before any training/validation code sees the dataset.
    development = [
        {**r, "quality": 0.0, "latency_ms": 0.0, "cost_micros": 0.0, "answer": ""}
        if r["partition"] == "test"
        else r
        for r in rows
    ]
    payload, metadata = calibration.train(development)
    ablation = legacy_fixed(calibration.partitions(development))
    freeze = dict(
        dataset_sha256=manifest["dataset_sha256"],
        artifact=payload,
        ablation=ablation,
        metadata=metadata,
        code_sha256={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [
                Path(__file__),
                Path(calibration.__file__),
                Path(intelligence.__file__),
            ]
        },
    )
    frozen = json.dumps(freeze, indent=2, allow_nan=False).encode()
    freeze_path = args.evidence / "frozen-estimators.json"
    if freeze_path.exists():
        previous = json.loads(freeze_path.read_text())
        assert (
            previous["artifact"] == payload
            and previous["ablation"] == ablation
            and previous["code_sha256"] == freeze["code_sha256"]
        ), "Frozen estimators differ; do not tune on test results"
    else:
        freeze_path.write_bytes(frozen)
    # Only now evaluate the unopened test outcomes.
    test = [r for r in rows if r["partition"] == "test"]
    result = dict(
        freeze_sha256=hashlib.sha256(freeze_path.read_bytes()).hexdigest(),
        sample_counts=manifest["sample_counts"],
        cost_basis="Zero local provider fees; electricity/hardware not measured; no paid API calls",
        actual_paid_api_cost=0,
        uncertainty=payload["quality_semantics"],
        baseline_policy="All five baselines select unconditionally; only adaptive enforces lower-bound floor. All use identical frozen model predictions. Local cost ties resolve by sorted model name.",
        oracle_feasibility={
            str(floor): float(
                np.mean(
                    [
                        max(r["quality"] for r in test if r["prompt_id"] == pid)
                        >= floor
                        for pid in sorted({r["prompt_id"] for r in test})
                    ]
                )
            )
            for floor in manifest["thresholds"]
        },
        adaptive_v2=evaluate(payload, test, manifest["thresholds"]),
        residual_ablation=evaluate(ablation, test, manifest["thresholds"]),
    )
    (args.evidence / "routing-results.json").write_text(
        json.dumps(result, indent=2, allow_nan=False)
    )
    print(
        json.dumps(
            dict(
                prediction_error=result["adaptive_v2"]["prediction_error"],
                metrics=[
                    r for r in result["adaptive_v2"]["metrics"] if r["floor"] == 0.7
                ],
                oracle=result["oracle_feasibility"],
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
