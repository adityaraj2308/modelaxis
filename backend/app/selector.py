"""Local pairwise utility routing. Scores measure relative success, never certainty."""

import re

from .mixed import FAST
from .tools_local import MODEL


def features(messages):
    text = " ".join(m["content"] for m in messages).lower()
    tests = [
        r"json|schema|array|object",
        r"print|script|sql|code|python|function|query",
        r"why|explain|sentence|summari|draft|write|brief|polite",
        r"\d",
        r"\b(?:only|alone|just)\b",
        r"\b(?:classify|choose|label|select|or)\b",
        r"\b(?:return|output|reply|give)\b",
        r"\b(?:from|name|who|which|earlier|extract|repeat)\b",
        r"[=:]",
        r"\b(?:before|after|remain|total|add|two|how many)\b",
    ]
    return [float(bool(re.search(p, text))) for p in tests] + [
        float(len(messages) > 1),
        min(2, len(text) / 100),
        float("?" in text),
    ]


def advantage(messages, weights):
    return weights[0] + sum(
        w * x for w, x in zip(weights[1:], features(messages), strict=True)
    )


WEIGHTS = [
    -0.06736343590418609,
    -0.47757236549197973,
    -0.03923501095179082,
    0.2767614224753452,
    0.09517363197371537,
    -0.04677003760715032,
    -0.22723339926578337,
    0.2876857104819952,
    0.10926834495660345,
    -0.26878380380305167,
    -0.33278486241988625,
    -0.17965633894391825,
    -0.2614958127059151,
    0.03938169155613059,
]


def route(messages, available, preference="balanced", floor=0.7):
    """Validated binary utility labels only support the standard answer floor."""
    if floor > 0.7:
        raise ValueError(
            "Smart has no evidence at this stricter floor. Use a qualified workspace policy."
        )
    delta = advantage(messages, WEIGHTS)
    # Relative utility is not an absolute probability. Latency objective uses
    # observed median ordering. Local tariffs tie, so cost breaks ties by quality.
    bonus = {"balanced": 0, "quality": -0.1, "latency": 0.1, "cost": -0.1}[preference]
    fast = delta + bonus >= 0
    order = [FAST, MODEL] if fast else [MODEL]
    eligible = [m for m in order if m in available]
    if not eligible:
        raise ValueError("No eligible local model for this request.")
    return dict(
        order=eligible,
        preference=preference,
        quality_floor=0.7,
        relative_score=round(delta, 5),
        calibration_success={FAST: 0.75 if delta >= 0 else 5 / 12, MODEL: 11 / 16},
        rationale="Pairwise rank with shorter median latency"
        if eligible[0] == FAST
        else "Quality anchor or limited candidate availability",
    )
