"""Pass 03 development-only fitting. No blind outcomes required."""

import json, sys
from pathlib import Path

sys.path.insert(0, str(Path("backend").resolve()))
from app import calibration as cal
from collections import defaultdict
import numpy as np

base = Path("pass03")
models = [
    "ollama/qwen2.5:0.5b",
    "ollama/qwen2.5:1.5b",
    "ollama/gemma3:1b",
    "ollama/qwen2.5:3b",
]


def part(f):
    if f == "copy":
        return "test"  # internal diagnostics only
    k = (
        int(f.split("-")[-1])
        if f.startswith("unit-")
        else [
            "duration",
            "record",
            "stock",
            "suffix",
            "parity",
            "ticket",
            "units",
        ].index(f)
    )
    return ("train", "validation", "calibration")[k % 3]


def rows():
    records = list(map(json.loads, (base / "dev.jsonl").read_text().splitlines()))
    assert (
        len(records)
        == len(set((r["model"], r["id"]) for r in records))
        == 88 * len(models)
    )
    return [
        dict(
            prompt=r["prompt"],
            model=r["model"],
            group_id=r["family"],
            partition=part(r["family"]),
            quality=r["quality"],
            cost_micros=0,
            latency_ms=r["latency_ms"],
        )
        for r in records
    ]


def crosscheck(data):
    report = {}
    for classify in [cal.task_type, cal.task_v3]:
        by = defaultdict(list)
        for r in data:
            if r["partition"] != "test":
                by[(r["model"], classify(r["prompt"]))].append(r)
        errors = []
        for (name, category), rs in by.items():
            for f in sorted(set(r["group_id"] for r in rs)):
                train = [r for r in rs if r["group_id"] != f]
                val = [r for r in rs if r["group_id"] == f]
                est = cal.bucket(cal.groups(train), 0, 0)
                errors.append(
                    dict(
                        model=name,
                        category=category,
                        family=f,
                        truth=float(np.mean(cal.groups(val))),
                        **est,
                    )
                )
        report[classify.__name__] = dict(
            family_mae=float(np.mean([abs(x["quality"] - x["truth"]) for x in errors])),
            family_mse=float(
                np.mean([(x["quality"] - x["truth"]) ** 2 for x in errors])
            ),
            rows=errors,
        )
        print(classify.__name__, report[classify.__name__]["family_mse"])
    (base / "group-check.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    data = rows()
    crosscheck(data)
    payload, metadata = cal.train(data)
    for m, v in payload["models"].items():
        print(
            m,
            [
                (k, b["independent_families"], round(b["quality_lower"], 3))
                for k, b in v["quality_buckets"].items()
            ],
        )
    (base / "dataset.json").write_text(
        json.dumps(dict(name="Pass 03 short answers", rows=data), indent=2)
    )
    (base / "fit.json").write_text(json.dumps(payload, sort_keys=True))
    (base / "training.json").write_text(json.dumps(metadata, indent=2))

