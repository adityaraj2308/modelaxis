"""Render measured results; no synthetic points or inferred missing observations."""

import argparse
import json
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

parser = argparse.ArgumentParser()
parser.add_argument("evidence", type=Path)
args = parser.parse_args()
data = json.loads((args.evidence / "routing-results.json").read_text())
rows = data["adaptive_v2"]["metrics"]
fig, axes = plt.subplots(1, 3, figsize=(13, 4))
for name, key in [
    ("Adaptive", "adaptive_v2"),
    ("Residual ablation", "residual_ablation"),
]:
    r = [x for x in data[key]["metrics"] if x["strategy"] == "adaptive"]
    axes[0].plot(
        [x["floor"] for x in r], [x["coverage"] for x in r], marker="o", label=name
    )
    axes[1].plot(
        [x["floor"] for x in r], [x["mean_quality"] for x in r], marker="o", label=name
    )
    axes[2].plot(
        [x["floor"] for x in r],
        [x["constraint_violation_rate"] for x in r],
        marker="o",
        label=name,
    )
for ax, title in zip(
    axes,
    [
        "Coverage / offered prompts",
        "Quality / answered prompts",
        "Violations / answered prompts",
    ],
):
    ax.set(title=title, xlabel="Quality floor", ylim=(-0.03, 1.03))
    ax.grid(alpha=0.2)
axes[0].legend(fontsize=8)
fig.suptitle("80 held-out prompts / 20 task families · actual local inference")
fig.tight_layout()
fig.savefig(args.evidence / "threshold-tradeoffs.png", dpi=170)
plt.close(fig)
selected = [x for x in rows if x["floor"] == 0.7]
fig, axes = plt.subplots(1, 3, figsize=(13, 4))
for ax, key, title in zip(
    axes,
    ["coverage", "mean_quality", "latency_ms"],
    ["Coverage", "Achieved mean quality", "Mean response latency (ms)"],
):
    for i, r in enumerate(selected):
        if r[key] is not None:
            ax.bar(
                i, r[key], color="#486b12" if r["strategy"] == "adaptive" else "#75828a"
            )
    ax.set_xticks(
        range(len(selected)), [r["strategy"] for r in selected], rotation=40, ha="right"
    )
    ax.set_title(title)
    ax.grid(axis="y", alpha=0.2)
fig.suptitle(
    "Quality floor 0.7 · baselines select unconditionally · local provider fee $0"
)
fig.tight_layout()
fig.savefig(args.evidence / "baseline-comparison.png", dpi=170)
plt.close(fig)
fig, ax = plt.subplots(figsize=(7, 5))
for model in data["adaptive_v2"]["prediction_error"]:
    points = [r for r in data["adaptive_v2"]["predictions"] if r["model"] == model]
    bins = {}
    for p in points:
        bins.setdefault(min(9, int(p["quality"] * 10)), []).append(p)
    means = [
        (
            sum(p["quality"] for p in values) / len(values),
            sum(p["actual_quality"] for p in values) / len(values),
            len(values),
        )
        for values in bins.values()
    ]
    ax.scatter(
        [v[0] for v in means],
        [v[1] for v in means],
        s=[v[2] * 6 for v in means],
        label=model.split("/")[-1],
        alpha=0.7,
    )
ax.plot([0, 1], [0, 1], color="gray", linestyle="--")
ax.set(
    xlabel="Mean predicted quality (0.1 bins)",
    ylabel="Mean achieved rubric quality",
    title="Held-out calibration: bubble area = sample count",
    xlim=(0, 1),
    ylim=(0, 1),
)
ax.legend()
ax.grid(alpha=0.2)
fig.tight_layout()
fig.savefig(args.evidence / "prediction-calibration.png", dpi=170)
print("Rendered three charts from routing-results.json")
