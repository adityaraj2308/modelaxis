"""Selective local inference for short answers. No access to reference answers."""

import json, re, operator, math
from fractions import Fraction

POOL = (
    "ollama/qwen2.5:3b",
    "ollama/gemma3:1b",
    "ollama/llama3.2:3b",
    "ollama/qwen2.5:1.5b",
)


def arithmetic(prompt):
    match = re.fullmatch(
        r"\s*(?:compute|calculate|evaluate|what is)\s+(-?\d{1,9})\s*([+*/-])\s*(-?\d{1,9})[.?]?(?: Return the answer alone, no explanation or Markdown\.)?\s*",
        prompt,
        re.I,
    )
    if not match:
        return None
    a, op, b = match.groups()
    try:
        return {
            "+": operator.add,
            "-": operator.sub,
            "*": operator.mul,
            "/": operator.truediv,
        }[op](Fraction(a), Fraction(b))
    except ZeroDivisionError:
        return None


def canonical(answer):
    text = answer.strip()
    if not text or len(text) > 512:
        return None
    if text[0] in "[{":
        try:

            def unique(items):
                if len(dict(items)) != len(items):
                    raise ValueError
                return dict(items)

            return json.dumps(
                json.loads(text, object_pairs_hook=unique),
                sort_keys=True,
                allow_nan=False,
            )
        except (ValueError, RecursionError):
            return None
    return text


def decide(prompt, answers):
    exact = arithmetic(prompt)
    seen = {}
    for name, answer in answers:
        if exact is not None:
            if (
                re.fullmatch(r"-?\d{1,20}(?:\.\d{1,10})?", answer.strip())
                and Fraction(answer.strip()) == exact
            ):
                return name, "verified arithmetic"
            continue
        key = canonical(answer)
        if key is None:
            continue
        if key in seen and seen[key] != name:
            return seen[
                key
            ], "agreement with " + name + " (correlated errors remain possible)"
        seen[key] = name
    return None, "insufficient evidence"
