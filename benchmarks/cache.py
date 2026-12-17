"""Real embedding-cache experiment; run after installing all-minilm in Ollama."""

import argparse
import json
import time
from pathlib import Path
import httpx

parser = argparse.ArgumentParser()
parser.add_argument("--session", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
session = json.loads(args.session.read_text())
client = httpx.Client(
    base_url="http://localhost:8000",
    timeout=120,
    trust_env=False,
    headers={"Origin": "http://localhost:3000"},
)
client.post(
    "/api/auth/login", json={"email": session["email"], "password": session["password"]}
).raise_for_status()
ws = session["workspace"]
client.delete(f"/api/workspaces/{ws}/cache").raise_for_status()
rows = []
for prompt, privacy in [
    ("Explain database caching", "public"),
    ("Explain database caching.", "public"),
    ("Explain database caching.", "private"),
    ("Explain database caching without encryption", "public"),
    ("Explain database caching.", "public"),
]:
    start = time.perf_counter()
    r = client.post(
        "/v1/chat/completions",
        headers={"X-Workspace-ID": ws},
        json={
            "model": "ollama/qwen2.5:0.5b",
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 96,
            "temperature": 0,
            "semantic_cache": True,
            "privacy": privacy,
        },
    )
    r.raise_for_status()
    rows.append(
        {
            "prompt": prompt,
            "privacy": privacy,
            "latency_ms": (time.perf_counter() - start) * 1000,
            "cache": r.json()["modelaxis"],
            "answer": r.json()["choices"][0]["message"]["content"],
        }
    )
    time.sleep(1.1)
assert (
    not rows[0]["cache"]["cache_hit"]
    and rows[1]["cache"].get("cache_type") == "semantic"
)
assert not rows[2]["cache"]["cache_hit"] and not rows[3]["cache"]["cache_hit"]
args.output.write_text(
    json.dumps(
        {
            "embedding_model": "all-minilm",
            "threshold": 0.97,
            "rows": rows,
            "limitation": "Five-request functional experiment, not a workload cache-hit-rate estimate",
        },
        indent=2,
    )
)
print("Real embedding hit, private bypass and changed-meaning bypass verified.")
