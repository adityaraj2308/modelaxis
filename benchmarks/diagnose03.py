"""Historical probe diagnosis and family breakdown. Development rows are in-sample."""

from pathlib import Path
import json, numpy as np
from fit03 import base, models
from app.intelligence import predict, select_model, Abstention
from app.calibration import task_type, task_v3

old = json.loads(Path("evidence/fit.json").read_bytes())
new = json.loads((base / "fit.json").read_bytes())
dev = [
    r
    for r in map(json.loads, (base / "dev.jsonl").read_text().splitlines())
    if r["id"].startswith("old-")
]
result = {}
for family in sorted(set(r["family"] for r in dev)):
    group = [r for r in dev if r["family"] == family]
    p = group[0]["prompt"]
    try:
        m = select_model(new, p)[0]
    except Abstention:
        m = None
    result[family] = dict(
        old_task=task_type(p),
        old_best_bound=max(s["quality_lower"] for s in predict(old, p)),
        new_task=task_v3(p),
        new_pick=m,
        passes={
            model: sum(x["quality"] for x in group if x["model"] == model)
            for model in models
        },
        feasible=len(set(r["prompt"] for r in group if r["quality"])),
    )
    print(family, task_type(p), task_v3(p), m, result[family]["feasible"])
(base / "diagnosis.json").write_text(json.dumps(result, indent=2))
data = json.loads((base / "scored.json").read_bytes())
print(
    "adaptive failures",
    [r["id"] for r in data if r["policy"] == "adaptive" and r["passed"] == 0],
)
for stage in ["before", "after"]:
    resources = json.loads((base / stage / "resource.json").read_bytes())
    load = json.loads((base / stage / "load-summary.json").read_bytes())
    print(
        stage,
        round(max(r["rss_bytes"] for r in resources) / 2**20, 2),
        resources[-1]["cpu_seconds"] - resources[0]["cpu_seconds"],
        sum(
            x["model"] == "ollama/stable" and x["status"] == 200
            for x in load["controlled_outage_recovery"]
        ),
    )
