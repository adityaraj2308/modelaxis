"""Lightweight prompt-level policy for local deterministic inference."""

import math, re
from .consensus import arithmetic, canonical
from .mixed_weights import WEIGHTS

FAST = "ollama/qwen2.5:1.5b"
STRONG = "ollama/qwen2.5:3b"


def features(prompt):
    text = prompt.lower()
    words = re.findall(r"\w+", text)
    return [
        min(len(words) / 35, 2),
        min(len(re.findall(r"\d+", text)) / 4, 2),
        min(len(re.findall(r"[^\w\s]", text)) / 12, 2),
        *[
            int(bool(re.search(pattern, text)))
            for pattern in (
                r"\bor\b",
                r"\bjson\b",
                r"\b(?:return|give|output|reply|answer)\b",
                r"\b(?:name|code|value|copy|read|extract|label|word)\b",
                r"\b(?:compute|calculate|total|sum|many|minutes|count|number)\b",
                r"\b(?:python|javascript|sql|code|print)\b",
                r"\b(?:why|how|explain|summarize|describe)\b",
                r"\b(?:only|alone|just)\b",
            )
        ],
    ]


def score(prompt, model):
    w = WEIGHTS[model]
    raw = 1 / (
        1 + math.exp(-w[0] - sum(x * b for x, b in zip(features(prompt), w[1:])))
    )
    # Regularize noisy per-prompt estimates toward historical success.
    prior = {FAST: 155 / 252, STRONG: 183 / 252}[model]
    return 0.5 * (prior + raw)


def plan(
    messages, floor=0.7, available=(FAST, STRONG), stream=False, policy="balanced"
):
    if not messages or messages[-1]["role"] != "user":
        raise ValueError("A final user message is required")
    prompt = messages[-1]["content"]
    context = " ".join(m["content"][-256:] for m in messages[:-1][-4:]) + " " + prompt
    contract = (
        "arithmetic"
        if len(messages) == 1 and arithmetic(prompt) is not None
        else "json"
        if re.search(r"\b(?:raw|only|in|valid) json\b", prompt, re.I)
        else "text"
    )
    if stream and contract != "text":
        raise ValueError("Use nonstreaming mode for output validation")
    scores = {m: score(context, m) for m in (FAST, STRONG) if m in available}
    # Exact arithmetic can be checked independently before returning anything.
    eligible = [
        m for m, p in scores.items() if p >= max(0.7, floor) or contract == "arithmetic"
    ]
    bonus = {"balanced": 0.08, "latency": 1, "quality": 0, "cost": 0}[policy]
    eligible.sort(key=lambda m: scores[m] + (bonus if m == FAST else 0), reverse=True)
    if contract == "arithmetic":
        eligible.sort(key=lambda m: m != FAST)
    return dict(
        order=eligible,
        estimates=scores,
        contract=contract,
        turns=len(messages),
        floor=max(0.7, floor),
        policy=policy,
    )


def valid(prompt, answer, contract):
    if not isinstance(answer, str) or not answer.strip():
        return False
    if contract == "arithmetic":
        from .consensus import decide

        return bool(decide(prompt, [("candidate", answer)])[0])
    if contract == "json":
        return answer.strip().startswith(("{", "[")) and canonical(answer) is not None
    return True
