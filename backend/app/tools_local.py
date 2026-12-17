"""Opt-in deterministic tools. A match must consume the entire single user turn."""

import re
from .consensus import arithmetic

MODEL = "ollama/qwen3:4b-instruct-2507-q4_K_M"
EXACT = "modelaxis/exact"
SYSTEM = "Be concise. Return only the requested result, with no explanation, preamble or formatting unless explicitly asked. For calculations and conversions return the bare number. For JSON return raw JSON only."
UNITS = (
    {"seconds": 1, "minutes": 60, "hours": 3600, "days": 86400},
    {"bytes": 1, "kib": 1024, "mib": 1048576, "gib": 1073741824},
)


def solve(messages):
    if len(messages) != 1 or messages[0]["role"] != "user":
        return None
    prompt = messages[0]["content"]
    if len(prompt) > 512:
        return None
    expr = arithmetic(prompt)
    if expr is not None and expr.denominator == 1:
        return str(expr.numerator)
    match = re.fullmatch(
        r"convert (\d{1,10}) ([a-z]+) to ([a-z]+)[.?]?", prompt, re.I | re.ASCII
    )
    if match:
        n, source, target = match.groups()
        for table in UNITS:
            if source.lower() in table and target.lower() in table:
                q, r = divmod(int(n) * table[source.lower()], table[target.lower()])
                if not r:
                    return str(q)
    match = re.fullmatch(
        r"(uppercase|lowercase|count characters): ([!-~](?:[ -~]*[!-~])?)",
        prompt,
        re.I | re.ASCII,
    )
    if match:
        op, value = match.groups()
        return {
            "uppercase": value.upper(),
            "lowercase": value.lower(),
            "count characters": str(len(value)),
        }[op.lower()]
    return None
