"""Tenant-local, quality-constrained selection from explicitly labelled evaluation data."""

import random
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import GroupShuffleSplit

STRATEGIES = ("adaptive", "random", "cheap", "fast", "quality", "rule")


def fit(rows):
    predictors = {}
    for model in sorted({r["model"] for r in rows}):
        subset = [r for r in rows if r["model"] == model]
        if len(subset) < 3:
            continue
        pipe = make_pipeline(
            TfidfVectorizer(analyzer="char", ngram_range=(2, 4), max_features=3000),
            Ridge(alpha=1.0),
        )
        pipe.fit([r["prompt"] for r in subset], [r["quality"] for r in subset])
        predictors[model] = (
            pipe,
            float(np.mean([r["cost_micros"] for r in subset])),
            float(np.mean([r["latency_ms"] for r in subset])),
        )
    return predictors


def choose(predictors, prompt, minimum=0.7, strategy="adaptive", seed=42):
    scores = [
        {
            "model": name,
            "quality": float(np.clip(pipe.predict([prompt])[0], 0, 1)),
            "cost_micros": cost,
            "latency_ms": latency,
        }
        for name, (pipe, cost, latency) in predictors.items()
    ]
    eligible = [s for s in scores if s["quality"] >= minimum]
    if not scores:
        raise ValueError("At least three labelled observations per model are required")
    if strategy == "adaptive":
        if not eligible:
            raise ValueError(
                "No model meets the predicted quality threshold; lower it explicitly or add evaluation data"
            )
        best = min(eligible, key=lambda s: (s["cost_micros"], s["latency_ms"]))
    elif strategy == "random":
        best = random.Random(seed).choice(scores)
    elif strategy == "cheap":
        best = min(scores, key=lambda s: s["cost_micros"])
    elif strategy == "fast":
        best = min(scores, key=lambda s: s["latency_ms"])
    elif strategy == "quality":
        best = max(scores, key=lambda s: s["quality"])
    else:
        best = (
            max(scores, key=lambda s: s["quality"])
            if len(prompt.split()) > 50 or "code" in prompt.lower()
            else min(scores, key=lambda s: s["cost_micros"])
        )
    return best["model"], {
        "strategy": strategy,
        "minimum_quality": minimum,
        "predicted": best,
        "candidates": scores,
        "warning": "Prediction, not a quality guarantee",
    }


def evaluate(rows):
    prompts = {r["prompt"] for r in rows}
    if len(prompts) < 10:
        raise ValueError("Provide at least 10 distinct prompts for held-out evaluation")
    train, test = next(
        GroupShuffleSplit(n_splits=1, test_size=0.3, random_state=42).split(
            rows, groups=[r["prompt"] for r in rows]
        )
    )
    predictors = fit([rows[i] for i in train])
    heldout = [rows[i] for i in test]
    results = {}
    for strategy in STRATEGIES:
        observed = []
        abstained = 0
        for n, prompt in enumerate(sorted({r["prompt"] for r in heldout})):
            available = {r["model"]: r for r in heldout if r["prompt"] == prompt}
            try:
                model, _ = choose(
                    {k: v for k, v in predictors.items() if k in available},
                    prompt,
                    strategy=strategy,
                    seed=42 + n,
                )
                observed.append(available[model])
            except ValueError:
                abstained += 1
        results[strategy] = {
            "samples": len(observed),
            "abstained": abstained,
            **{
                key: float(np.mean([r[key] for r in observed])) if observed else None
                for key in ("quality", "cost_micros", "latency_ms")
            },
            "quality_pass_rate": float(np.mean([r["quality"] >= 0.7 for r in observed]))
            if observed
            else None,
        }
    return {
        "seed": 42,
        "train_rows": len(train),
        "test_rows": len(test),
        "split": "held out by exact prompt",
        "strategies": results,
        "provenance": "User-supplied observations; not independently verified",
    }
