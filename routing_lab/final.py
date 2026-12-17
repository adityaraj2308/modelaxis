"""Precommit before any evaluation. No grader or reference is used to choose."""

from common import *
from app.quality import choose
from prepare import vectors
import numpy as np

policy = read(D / "research.json")
names = [A, B, L]


def orders(q, v):
    kw = dict.fromkeys(names, 0)
    return choose(policy, q["messages"], v, kw)


def freeze():
    assert not list(OUT.glob("fresh-*.jsonl"))
    v = vectors("test")
    sims = v @ vectors("dev").T
    assert sims.max() < 0.96
    plan = [orders(q, x) for q, x in zip(read(D / "holdout.json"), v, strict=True)]
    (OUT / "locked-plan.json").write_text(json.dumps(plan, indent=2))
    (OUT / "protocol.json").write_text(
        json.dumps(
            dict(
                primary="semantic with calibrated offsets, balanced; no tools. Fixed strongest Qwen3 chosen on development. Binary floor 0.7. 60 cases, 30 paired families. Prior rigid grade + two-word alliteration regex. English and multilingual casefold except case task. Check risk curve separately, no post-test adjustment.",
                thresholds=">=80% coverage, >=90% accepted, <10% violations. Benefit requires paired family bootstrap 95% lower quality delta >0 or upper latency delta <0 at matched coverage and quality lower delta >=-0.02. Compare all fixed, eligibility matched anchor, length rule single <=80, previous Smart, match-two cascade, oracle.",
                secondary="If top choice fails a predeclared format check (digits only, JSON, yes/no or one word), try next qualified model once and otherwise decline. Also report exact agreement of fast and anchor. Sum both attempts.",
                order="Three rotated blocks, fresh sessions, temperature 0 and 96 tokens. Count first loads. Replay includes serial time and excludes shared encoder. No latency claim across differently resident models.",
                candidates=names,
                seed=889,
                replicates=10000,
                maximum_dev_cosine=float(sims.max()),
            ),
            indent=2,
        )
    )
    files = (
        [
            OUT / k
            for k in (
                "protocol.json",
                "locked-plan.json",
                "models.txt",
                "dev-vectors.jsonl",
                "test-vectors.jsonl",
                "development.json",
                "llama.jsonl",
            )
        ]
        + [
            D / k
            for k in (
                "research.json",
                "holdout.json",
                "common.py",
                "prepare.py",
                "fit.py",
                "final.py",
            )
        ]
        + [
            Path(k)
            for k in (
                "backend/app/quality.py",
                "backend/app/selector.py",
                "benchmarks/transfer.py",
                "backend/app/tools_local.py",
            )
        ]
    )
    (OUT / "frozen.json").write_text(
        json.dumps({p.as_posix(): digest(p) for p in files}, indent=2)
    )


def verify():
    for k, h in read(OUT / "frozen.json").items():
        if digest(k) != h:
            raise ValueError(k)


def run():
    verify()
    # Rotate order within each third while keeping adjacent models resident.
    qs = read(D / "holdout.json")
    for i in range(3):
        for j in range(3):
            name = names[(i + j) % 3]
            collect(qs[20 * i : 20 * (i + 1)], [name], OUT / f"fresh-{i}-{j}.jsonl")


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        freeze()
    else:
        run()
