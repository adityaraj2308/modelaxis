"""Reproduce figures and threshold sensitivity from saved real observations."""

import argparse
import json
import sys
from pathlib import Path
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.intelligence import train, split_rows, select_model

parser = argparse.ArgumentParser()
parser.add_argument("evidence", type=Path)
args = parser.parse_args()
root = args.evidence
rows = [
    json.loads(line) for line in (root / "observations.jsonl").read_text().splitlines()
]
payload, metadata = train(rows)
test = split_rows(rows)["test"]
thresholds = []
(root / "reproduced-coefficients.json").write_text(json.dumps(payload, indent=2))
for floor in [0, 0.1, 0.3, 0.5, 0.7, 0.9]:
    selected = []
    for prompt in sorted({r["prompt"] for r in test}):
        obs = {r["model"]: r for r in test if r["prompt"] == prompt}
        try:
            name, _ = select_model(payload, prompt, minimum=floor, available=set(obs))
            selected.append(obs[name])
        except ValueError:
            pass
    thresholds.append(
        {
            "floor": floor,
            "coverage": len(selected) / len({r["prompt"] for r in test}),
            "quality": float(np.mean([r["quality"] for r in selected]))
            if selected
            else None,
            "note": "descriptive sensitivity only; thresholds not optimized on test labels",
        }
    )
(root / "threshold-sensitivity.json").write_text(json.dumps(thresholds, indent=2))
fig, ax = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
names = sorted({r["model"] for r in rows})
categories = sorted({r["category"] for r in rows})
for i, name in enumerate(names):
    values = [
        np.mean(
            [
                r["quality"]
                for r in rows
                if r["model"] == name and r["category"] == category
            ]
        )
        for category in categories
    ]
    ax[0].barh(
        np.arange(len(categories)) + (i - 0.5) * 0.35,
        values,
        height=0.35,
        label=name,
        color=["#547314", "#354f6d"][i],
    )
ax[0].set_yticks(range(len(categories)), categories)
ax[0].set_xlim(0, 1)
ax[0].set_xlabel("Mean rubric score (all 100 sampled prompts)")
ax[0].legend(fontsize=7)
ax[1].plot(
    [r["floor"] for r in thresholds],
    [r["coverage"] for r in thresholds],
    marker="o",
    color="#547314",
)
ax[1].set(
    xlabel="Requested quality floor",
    ylabel="Held-out routing coverage",
    ylim=(-0.05, 1.05),
    title="Abstention is visible, not counted as success",
)
fig.suptitle("ModelAxis: measured local evaluation, 200 responses")
fig.savefig(root / "quality-and-coverage.png", dpi=160)
plt.close(fig)
load = json.loads((root / "load-summary.json").read_text())["phases"]
fig, ax = plt.subplots(1, 2, figsize=(10, 3.5), layout="constrained")
ax[0].plot(
    [r["concurrency"] for r in load],
    [r["requests_per_second"] for r in load],
    marker="o",
)
ax[0].set(xlabel="Concurrent clients", ylabel="Requests / second")
for p in (50, 95, 99):
    ax[1].plot(
        [r["concurrency"] for r in load],
        [r[f"p{p}_ms"] for r in load],
        marker="o",
        label=f"P{p}",
    )
ax[1].set(xlabel="Concurrent clients", ylabel="Gateway round-trip latency (ms)")
ax[1].legend()
fig.suptitle("Simulated provider (20 ms): 1,200 real gateway requests")
fig.savefig(root / "gateway-load.png", dpi=160)
plt.close(fig)
summary = {
    name: {
        "responses": sum(r["model"] == name for r in rows),
        "quality": float(np.mean([r["quality"] for r in rows if r["model"] == name])),
        "success_rate": float(
            np.mean([r["quality"] == 1 for r in rows if r["model"] == name])
        ),
        "p95_ms": float(
            np.percentile([r["latency_ms"] for r in rows if r["model"] == name], 95)
        ),
    }
    for name in names
}
(root / "model-summary.json").write_text(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2))
