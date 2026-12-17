"""Real local-provider evaluation. No cloud calls; raw responses persist after each call."""

import argparse
import json
import os
import platform
import secrets
import sys
import time
from pathlib import Path
import httpx
from dataset import build, score

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://localhost:8000")
parser.add_argument("--output", type=Path, required=True)
parser.add_argument(
    "--session",
    type=Path,
    required=True,
    help="Private local session file; never package this file",
)
parser.add_argument("--per-family", type=int, default=2)
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
client = httpx.Client(
    base_url=args.url,
    timeout=150,
    headers={"Origin": "http://localhost:3000"},
    trust_env=False,
)
if args.session.exists():
    session = json.loads(args.session.read_text())
    r = client.post(
        "/api/auth/login",
        json={"email": session["email"], "password": session["password"]},
    )
    r.raise_for_status()
else:
    session = {
        "email": f"evidence-{secrets.token_hex(4)}@example.test",
        "password": secrets.token_urlsafe(24),
    }
    r = client.post(
        "/api/auth/register", json={**session, "workspace": "Local evaluation lab"}
    )
    r.raise_for_status()
    session["workspace"] = r.json()["workspace_id"]
    args.session.write_text(json.dumps(session))
workspace = session["workspace"]
headers = {"X-Workspace-ID": workspace}
models = [m for m in client.get("/api/models").json() if m["local"]]
assert len(models) >= 2, "Install at least two local models for comparison"
models = models[:2]
rows = build()
sample = [r for r in rows if int(r["id"].split("-")[-1]) % 10 < args.per_family]
rawpath = args.output / "observations.jsonl"
previous = (
    [json.loads(line) for line in rawpath.read_text().splitlines()]
    if rawpath.exists()
    else []
)
done = {(r["prompt_id"], r["model"]) for r in previous}
with rawpath.open("a", encoding="utf-8") as out:
    for model in models:
        for task in sample:
            if (task["id"], model["id"]) in done:
                continue
            time.sleep(1.1)  # Respect the default 60 requests/minute workspace limit.
            started = time.perf_counter()
            response = client.post(
                "/v1/chat/completions",
                headers=headers,
                json={
                    "model": model["id"],
                    "messages": [{"role": "user", "content": task["prompt"]}],
                    "max_tokens": 96,
                    "temperature": 0,
                },
            )
            elapsed = (time.perf_counter() - started) * 1000
            data = response.json()
            answer = data.get("choices", [{"message": {"content": ""}}])[0][
                "message"
            ].get("content", "")
            record = {
                "prompt_id": task["id"],
                "prompt": task["prompt"],
                "group_id": task["group_id"],
                "category": task["category"],
                "model": model["id"],
                "quality": score(answer, task) if response.is_success else 0,
                "cost_micros": 0,
                "cost_basis": "zero provider fee; electricity/hardware excluded",
                "latency_ms": round(elapsed, 3),
                "status": response.status_code,
                "answer": answer,
                "usage": data.get("usage", {}),
                "rubric": task["rubric"],
                "expected": task["expected"],
            }
            out.write(json.dumps(record) + "\n")
            out.flush()
            previous.append(record)
            print(
                f"{len(previous)}/{len(models) * len(sample)} {model['name']} {task['id']} quality={record['quality']:.2f} latency={elapsed:.0f}ms",
                flush=True,
            )
observations = [
    {
        k: r[k]
        for k in (
            "prompt",
            "group_id",
            "category",
            "model",
            "quality",
            "cost_micros",
            "latency_ms",
        )
    }
    for r in previous
]
(args.output / "dataset-observations.json").write_text(
    json.dumps(
        {
            "name": "Local evaluation: 100 stratified authored prompts",
            "rows": observations,
        },
        indent=2,
    )
)
response = client.post(
    f"/api/workspaces/{workspace}/datasets",
    json={"name": "Local evaluation: stratified authored tasks", "rows": observations},
)
response.raise_for_status()
dataset_id = response.json()["id"]
response = client.post(f"/api/workspaces/{workspace}/datasets/{dataset_id}/train")
response.raise_for_status()
version = response.json()["id"]
for _ in range(120):
    registry = client.get(f"/api/workspaces/{workspace}/routing").json()
    artifact = next(r for r in registry["versions"] if r["id"] == version)
    if artifact["status"] in ("ready", "failed"):
        break
    time.sleep(1)
assert artifact["status"] == "ready", artifact
client.post(
    f"/api/workspaces/{workspace}/routing/{version}/activate"
).raise_for_status()
session["routing_version"] = version
args.session.write_text(json.dumps(session))
(args.output / "routing-comparison.json").write_text(
    json.dumps(artifact["metadata"], indent=2)
)
(args.output / "environment.json").write_text(
    json.dumps(
        {
            "platform": platform.platform(),
            "python": sys.version,
            "logical_cpus": os.cpu_count(),
            "models": models,
            "dataset_prompts": 500,
            "sample_prompts": len(sample),
            "observations": len(previous),
            "sampling": "first N variants in each of 50 task families; deterministic, no test labels used during model selection",
            "source": "actual local Ollama inference through ModelAxis HTTP gateway",
            "paid_api_calls": 0,
            "local_provider_fee": 0,
            "limitations": [
                "synthetic authored short tasks",
                "small local models",
                "rubric-based automatic grading, not human evaluation",
                "same-machine sequential inference; not production latency",
                "group-held-out routing comparison replays observed model outcomes; it is not a prospective A/B trial",
            ],
        },
        indent=2,
    )
)
print("Evaluation and background training complete.", flush=True)
