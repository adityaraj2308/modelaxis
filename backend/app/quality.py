"""Data-only versioned panel policy. Never execute a model supplied by a tenant."""

import json, hashlib, hmac, math
import numpy as np
from .selector import features


def vector(messages, embedding):
    x = np.asarray(embedding, dtype=float)
    if x.shape != (384,) or not np.isfinite(x).all() or np.linalg.norm(x) < 1e-8:
        raise ValueError("Invalid encoder output")
    return np.r_[x / np.linalg.norm(x), features(messages)]


def load(blob, signature, key, approved):
    if (
        len(key) < 32
        or len(blob) > 8000000
        or not hmac.compare_digest(hmac.digest(key, blob, "sha256").hex(), signature)
    ):
        raise ValueError("Untrusted routing artifact")
    p = json.loads(blob)
    if (
        p["schema"] != 1
        or p["floor"] != 0.7
        or p["version"] != approved
        or not p["models"]
    ):
        raise ValueError("Unexpected policy")
    evidence = p["evaluation"]
    if not (
        evidence["n"] >= 50
        and 0.8 <= evidence["coverage"] <= 1
        and 0.90 < evidence["accuracy"] <= 1
        and evidence["advantage"] is True
    ):
        raise ValueError("Research only")
    return p


def forecast(policy, messages, embedding):
    x = vector(messages, embedding)
    mat = np.asarray(policy["examples"])
    sim = mat[:, :384] @ x[:384]
    preds = {}
    for name, record in policy["models"].items():
        method = policy["method"]
        if method == "retrieval":
            idx = np.argsort(-sim)[:12]
            raw = (np.array(record["labels"])[idx].sum() + 2 * record["prior"]) / (
                len(idx) + 2
            )
        elif method == "constant":
            raw = record["prior"]
        else:
            raw = 1 / (1 + math.exp(-float(x @ record["coef"] + record["intercept"])))
        a, b = record["calibration"]
        z = np.log(np.clip(raw, 0.001, 0.999) / np.clip(1 - raw, 0.001, 0.999))
        preds[name] = float(1 / (1 + math.exp(-(a * z + b))))
    return preds, float(sim.max())


def choose(
    policy, messages, embedding, eligible, preference="balanced", threshold=None
):
    probs, nearest = forecast(policy, messages, embedding)
    threshold = policy["threshold"] if threshold is None else threshold
    scores = {}
    if nearest >= policy["ood_min"]:
        for name, prob in probs.items():
            if name not in eligible or prob < threshold:
                continue
            m = policy["models"][name]
            scores[name] = (
                prob
                - {
                    "balanced": 0.025 * m["median_ms"] / 1000,
                    "latency": 0.10 * m["median_ms"] / 1000,
                    "quality": 0,
                    "cost": 0.01 * eligible[name],
                }[preference]
            )
    return dict(
        order=sorted(scores, key=scores.get, reverse=True),
        probabilities=probs,
        similarity=nearest,
        minimum_probability=threshold,
        minimum_quality=0.7,
        version=policy["version"],
        preference=preference,
    )


def eligible(
    policy,
    models,
    versions,
    credentialed,
    healthy,
    private,
    stream,
    context,
    budget,
    latency,
):
    """Input prices in micro USD per token. Use a conservative upper bound for admission."""
    result = {}
    for name, rec in policy["models"].items():
        m = models.get(name)
        if (
            not m
            or not rec["qualified"]
            or not rec["digest"]
            or versions.get(name) != rec["digest"]
            or name not in healthy
        ):
            continue
        if not m.local and (private or m.provider not in credentialed):
            continue
        if stream and "streaming" not in m.capabilities:
            continue
        if "text" not in m.capabilities or context > min(
            rec["context"], m.context_length or rec["context"]
        ):
            continue
        cost = math.ceil(context * max(m.input_micros, m.output_micros))
        if cost <= budget and rec["p95_ms"] <= latency:
            result[name] = cost
    return result
