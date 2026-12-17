"""Group-aware quality estimates. Credible bounds describe a task mean, not a guaranteed answer."""

import hashlib, json, re, time
import numpy as np
from scipy.stats import beta
from sklearn.linear_model import Ridge

PARTITIONS = ("train", "validation", "calibration", "test")


def task_type(prompt):
    p = prompt.lower()
    if "python" in p:
        return (
            "debugging"
            if any(w in p for w in ("exception", "debug"))
            else "programming"
        )
    if "json" in p:
        return "json"
    if any(w in p for w in ("summarize", "condense", "summary")):
        return "summarization"
    if "extract" in p:
        return "extraction"
    if any(
        w in p
        for w in (
            "classify",
            "label the intent",
            "spam or legitimate",
            "choose a topic label",
            "sentiment",
        )
    ):
        return "classification"
    if any(
        w in p
        for w in (
            "calculate",
            "multiply",
            "solve for",
            "rectangle",
            "shop has",
            "remainder of",
            "divided by",
            "greatest common divisor",
            "triangle",
            "percent",
            "average of",
        )
    ):
        return "math"
    if any(
        w in p
        for w in (
            "answer yes or no",
            "reply yes or no",
            "weekday",
            "marbles",
            "youngest",
            "queue has",
            "sequence doubles",
            "order these integers",
        )
    ):
        return "reasoning"
    if any(
        w in p
        for w in (
            "return the word",
            "write exactly",
            "reverse of",
            "uppercase",
            "output exactly",
            "remove all spaces",
            "third word",
            "first letter",
            "separated by a single hyphen",
        )
    ):
        return "instruction"
    return "knowledge"


def task_v3(prompt):
    """Prefer a recognizable response format over an incidental topic."""
    text = prompt.lower()
    if re.search(
        r"\b(classify|classification|choose|select|label|sentiment)\b", text
    ) or (" or " in text and len(text) < 300 and "?" in text):
        return "choice"
    if re.search(r"\b(extract|read|return the word|first item)\b", text):
        return "extraction"
    if re.search(r"\b(how many|twice|half of|percent of)\b", text):
        return "math"
    return task_type(prompt)


def task_final(prompt):
    # Requested output has priority over subject nouns and source format.
    text = prompt.casefold()
    if any(x in text for x in ("python", "traceback")):
        return task_type(prompt)
    if "json" in text and not re.search(r"\b(extract|read|retrieve)\b", text):
        return "json"
    if re.search(r"\b(extract|read|retrieve)\b", text):
        return "extraction"
    if (
        len(text) < 320
        and re.search(r"\bor\b", text)
        and (
            "?" in text
            or re.search(
                r"\b(choose|one|label|select|summarize|classify|condense)\b", text
            )
        )
    ):
        return "choice"
    return task_v3(prompt)


def partitions(rows):
    from .intelligence import group_key

    if any(r.get("partition") not in PARTITIONS for r in rows):
        raise ValueError(
            "Every observation needs train, validation, calibration or test partition"
        )
    assigned = {}
    canonical = {}
    for r in rows:
        group = r.get("group_id") or group_key(r)
        part = r["partition"]
        key = group_key(r)
        if group in assigned and assigned[group] != part:
            raise ValueError("Prompt family crosses partitions")
        if key in canonical and canonical[key] != part:
            raise ValueError("Normalized duplicate crosses partitions")
        assigned[group] = part
        canonical[key] = part
    parts = {p: [r for r in rows if r["partition"] == p] for p in PARTITIONS}
    keys = list(canonical)
    tokens = {k: set(re.findall(r"[a-z#]+", k)) for k in keys}
    for i, left in enumerate(keys):
        for right in keys[:i]:
            if (
                canonical[left] != canonical[right]
                and tokens[left]
                and len(tokens[left] & tokens[right])
                / len(tokens[left] | tokens[right])
                >= 0.95
            ):
                raise ValueError("Near-duplicate prompt crosses partitions")
    if any(not values for values in parts.values()):
        raise ValueError("All four partitions must contain observations")
    if len({r["model"] for r in rows}) > 100:
        raise ValueError("Too many candidate models")
    return parts


def groups(rows):
    from .intelligence import group_key

    parent = {}
    family = {}

    def root(key):
        parent.setdefault(key, key)
        if parent[key] != key:
            parent[key] = root(parent[key])
        return parent[key]

    for r in rows:
        key = group_key(r)
        root(key)
        label = r.get("group_id") or key
        if label in family:
            parent[root(key)] = root(family[label])
        family[label] = key
    keys = list(parent)
    tokens = {k: set(re.findall(r"[a-z#]+", k)) for k in keys}
    for i, left in enumerate(keys):
        for right in keys[:i]:
            if (
                tokens[left]
                and len(tokens[left] & tokens[right])
                / len(tokens[left] | tokens[right])
                >= 0.95
            ):
                parent[root(left)] = root(right)
    # Collapse duplicate prompt rows before family averaging (duplicate imports cannot change support).
    prompts = {}
    for r in rows:
        prompts.setdefault((root(group_key(r)), r["prompt"]), []).append(
            float(r["quality"])
        )
    out = {}
    for (group, _), values in prompts.items():
        out.setdefault(group, []).append(float(np.mean(values)))
    return [float(np.mean(values)) for values in out.values()]


def bucket(values, global_mean, strength):
    # Each task family contributes at most one effective observation.
    a = 0.5 + strength * global_mean + sum(values)
    b = 0.5 + strength * (1 - global_mean) + len(values) - sum(values)
    return {
        "quality": a / (a + b),
        "quality_lower": float(beta.ppf(0.1, a, b)),
        "independent_families": len(values),
    }


def train(rows):
    from .intelligence import features, DIM

    started = time.perf_counter()
    parts = partitions(rows)
    models = {}
    validation = {}
    for name in sorted({r["model"] for r in rows}):
        tr = [r for r in parts["train"] if r["model"] == name]
        va = [r for r in parts["validation"] if r["model"] == name]
        ca = [r for r in parts["calibration"] if r["model"] == name]
        if len(groups(tr)) < 5 or not va or not ca:
            continue
        mean = float(np.mean(groups(tr)))
        types = sorted({task_final(r["prompt"]) for r in tr})
        candidates = []
        for strength in (2.0, 5.0, 10.0):
            buckets = {
                t: bucket(
                    groups([r for r in tr if task_final(r["prompt"]) == t]),
                    mean,
                    strength,
                )
                for t in types
            }
            default = bucket(groups(tr), 0.5, 0)
            error = float(
                np.mean(
                    [
                        (
                            buckets.get(task_final(r["prompt"]), default)["quality"]
                            - r["quality"]
                        )
                        ** 2
                        for r in va
                    ]
                )
            )
            candidates.append((error, strength, buckets, default))
        mse, strength, buckets, default = min(candidates, key=lambda x: x[0])
        residuals = groups(
            [
                {
                    **r,
                    "quality": buckets.get(task_final(r["prompt"]), default)["quality"]
                    - r["quality"],
                }
                for r in ca
            ]
        )
        bias = max(0.0, float(np.mean(residuals)))
        for b in [default, *buckets.values()]:
            b["quality"] = max(0, b["quality"] - bias)
            b["quality_lower"] = max(0, b["quality_lower"] - bias)
        # A calibration fold can veto a task, never raise its estimate.
        # A template contributes one family regardless of its row count.
        for task in types:
            folds = [
                [r for r in fold if task_final(r["prompt"]) == task]
                for fold in (tr, va, ca)
            ]
            fit_rows = folds[0] + folds[1]
            values = groups(fit_rows)
            checks = groups(folds[2])
            corroborated = bool(
                folds[0]
                and folds[1]
                and len(values) >= 5
                and checks
                and np.mean(checks) >= 0.7
            )
            if not corroborated:
                buckets[task]["quality_lower"] = 0.0
                buckets[task]["gate"] = "Missing support or unsuccessful calibration"
                continue
            estimate = bucket(values, 0, 0)
            passes = groups(
                [{**r, "quality": float(r["quality"] >= 0.7)} for r in fit_rows]
            )
            estimate["quality_lower"] = min(
                estimate["quality_lower"], bucket(passes, 0, 0)["quality_lower"]
            )
            estimate["method"] = "pooled-family-jeffreys"
            estimate["fit_families"] = len(values)
            estimate["calibration_families"] = len(checks)
            estimate["calibration_mean"] = float(np.mean(checks))
            estimate["independent_families"] = len(values) + len(checks)
            buckets[task] = estimate
        default.update(quality_lower=0.0, gate="Unseen task")
        x = features([r["prompt"] for r in tr])
        xv = features([r["prompt"] for r in va])
        y = np.array(
            [
                [r["quality"], np.log1p(r["cost_micros"]), np.log1p(r["latency_ms"])]
                for r in tr
            ]
        )
        yv = np.array(
            [[np.log1p(r["cost_micros"]), np.log1p(r["latency_ms"])] for r in va]
        )
        options = []
        for alpha in (1.0, 10.0):
            fit = Ridge(alpha=alpha).fit(x, y)
            error = float(np.mean((fit.predict(xv)[:, 1:] - yv) ** 2))
            options.append((error, alpha, fit))
        _, alpha, fit = min(options, key=lambda x: x[0])
        models[name] = {
            "coefficients": fit.coef_.tolist(),
            "intercept": fit.intercept_.tolist(),
            "quality_margin": 0,
            "quality_head": "task-beta-v2",
            "quality_buckets": buckets,
            "quality_default": default,
            "prior_strength": strength,
            "calibration_bias": bias,
            "development_mae_on_validation": float(
                np.mean(
                    [
                        abs(
                            buckets.get(task_final(r["prompt"]), default)["quality"]
                            - r["quality"]
                        )
                        for r in va
                    ]
                )
            ),
            "alpha": alpha,
            "training_rows": len(tr),
        }
        validation[name] = {
            "selected_strength": strength,
            "validation_mse_before_calibration": mse,
            "calibration_overprediction_adjustment": bias,
            "train_families": len(groups(tr)),
            "calibration_families": len(residuals),
        }
    if not models:
        raise ValueError("Insufficient independently grouped training/calibration data")
    payload = {
        "schema": 2,
        "task_version": 4,
        "feature_version": "word-hash-128-category-complexity-v1",
        "dimension": DIM,
        "models": models,
        "quality_semantics": "Expected rubric score for inferred task type; approximate 90% Bayesian lower credible bound on task mean, not per-answer guarantee",
    }
    metadata = {
        "algorithm": "Family Jeffreys fit on train + validation with independent calibration veto; shrinkage for unsupported diagnostics; Ridge cost/latency",
        "split": {p: len(v) for p, v in parts.items()},
        "groups": {p: len(groups(v)) for p, v in parts.items()},
        "training_ms": round((time.perf_counter() - started) * 1000, 2),
        "seed": 42,
        "validation": validation,
        "dataset_sha256": hashlib.sha256(
            json.dumps(rows, sort_keys=True).encode()
        ).hexdigest(),
        "uncertainty": payload["quality_semantics"],
    }
    return payload, metadata


def validate(payload):
    if payload.get("task_version", 2) not in (2, 3, 4):
        raise ValueError("Unsupported task representation")
    for m in payload["models"].values():
        if (
            m.get("quality_head") != "task-beta-v2"
            or not 0 <= m.get("calibration_bias", -1) <= 1
        ):
            raise ValueError("Invalid calibrated head")
        buckets = m.get("quality_buckets", {})
        if not isinstance(buckets, dict) or len(buckets) > 20:
            raise ValueError("Invalid quality buckets")
        for b in [m.get("quality_default", {}), *buckets.values()]:
            if (
                not 0 <= b.get("quality_lower", -1) <= b.get("quality", -1) <= 1
                or not 0 <= b.get("independent_families", -1) <= 5000
            ):
                raise ValueError("Invalid calibrated bound")
