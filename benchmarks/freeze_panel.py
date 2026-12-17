from duel import R, D, E, digest, cases, transfer, json, tools
from app.selector import route, FAST, MODEL
from difflib import SequenceMatcher
from pathlib import Path


def key(q):
    return " ".join(" ".join(m["content"] for m in q["messages"]).casefold().split())


assert not (R / "test.jsonl").exists()
prior = [key(q) for q in list(transfer()) + cases("train") + cases("calibration")]
plan = []
for q in cases("test"):
    similarity = max(SequenceMatcher(None, key(q), s).ratio() for s in prior)
    if q["kind"] != "exact":
        assert similarity < 0.85, (q["id"], similarity)
        prior.append(key(q))
        assert tools.solve(q["messages"]) is None
        decision = route(q["messages"], [FAST, MODEL])
    else:
        assert tools.solve(q["messages"]) == q["expected"]
        decision = "tool"
    plan.append([q["id"], similarity, decision])
(R / "plan.json").write_text(json.dumps(plan, indent=2))
(D / "protocol.json").write_text(
    json.dumps(
        dict(
            primary="54 non-tool cases / 27 paired families. Same concise system and cap, paired HTTPS replay, balanced score >=0 chooses 1.5B. Exact six separately shared. No retuning.",
            grading="transfer.grade unchanged, binary >=0.7, human-unverified keyword proxies. Exact tools case-sensitive.",
            gates="coverage >=.80, accuracy >.90, risk <.10. Compare 4B quality and serial elapsed time with paired family bootstrap 95%, 10000 seed 714. No superiority claim if interval crosses zero.",
            baselines="fixed both, speed bonus .1, cost and quality margin .1, short <=80 single-turn rule, selective anchor excludes prompts with digits, prior Local Smart=anchor, previous Adaptive eligibility replay, agreement, schema escalation, oracle.",
        ),
        indent=2,
    )
)
files = [
    D / "test.txt",
    D / "protocol.json",
    D / "calibration.txt",
    R / "plan.json",
    R / "train.jsonl",
    R / "calibration.jsonl",
    E / "qualification.jsonl",
    E / "transfer.jsonl",
] + [
    Path(k)
    for k in "benchmarks/duel.py benchmarks/transfer.py benchmarks/fit_pair.py backend/app/selector.py backend/app/tools_local.py backend/app/gateway.py".split()
]
(R / "lock.json").write_text(
    json.dumps({str(p.as_posix()): digest(p) for p in files}, indent=2)
)
