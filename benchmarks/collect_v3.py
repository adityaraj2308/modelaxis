"""Collect locked-manifest local inference. Do not print held-out quality during development."""

import argparse, hashlib, json, time, secrets
from pathlib import Path
import httpx
from dataset import score

parser = argparse.ArgumentParser()
parser.add_argument("--session", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
root = Path(__file__).parent / "data"
manifest = json.loads((root / "manifest-v3.json").read_text())
raw = (root / "prompts-v3.json").read_bytes()
assert hashlib.sha256(raw).hexdigest() == manifest["dataset_sha256"]
rows = [r for r in json.loads(raw) if r["sampled"]]
args.output.mkdir(parents=True, exist_ok=True)
(args.output / "manifest.json").write_text(json.dumps(manifest, indent=2))
c = httpx.Client(
    base_url="http://localhost:8000",
    timeout=150,
    trust_env=False,
    headers={"Origin": "http://localhost:3000"},
)
if args.session.exists():
    session = json.loads(args.session.read_text())
else:
    session = {
        "email": f"evaluation-{secrets.token_hex(8)}@example.test",
        "password": secrets.token_urlsafe(32),
    }
    registered = c.post(
        "/api/auth/register", json={**session, "workspace": "Local routing evaluation"}
    )
    registered.raise_for_status()
    session["workspace"] = registered.json()["workspace_id"]
    args.session.parent.mkdir(parents=True, exist_ok=True)
    args.session.write_text(json.dumps(session))
    args.session.chmod(0o600)
c.post(
    "/api/auth/login", json={"email": session["email"], "password": session["password"]}
).raise_for_status()
ws = session["workspace"]
path = args.output / "observations.jsonl"
old = [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []
done = {(x["prompt_id"], x["model"]) for x in old if x["status"] == 200}
with path.open("a", encoding="utf-8") as out:
    for model in manifest["models"]:
        assert model.startswith("ollama/"), "Paid calls are not authorized"
        for task in rows:
            if (task["id"], model) in done:
                continue
            time.sleep(1.05)
            start = time.perf_counter()
            response = c.post(
                "/v1/chat/completions",
                headers={"X-Workspace-ID": ws},
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": task["prompt"]}],
                    "max_tokens": manifest["max_tokens"],
                    "temperature": 0,
                },
            )
            elapsed = (time.perf_counter() - start) * 1000
            data = response.json()
            answer = data.get("choices", [{"message": {"content": ""}}])[0][
                "message"
            ].get("content", "")
            record = {
                **task,
                "prompt_id": task["id"],
                "model": model,
                "answer": answer,
                "status": response.status_code,
                "quality": score(answer, task) if response.is_success else None,
                "latency_ms": elapsed,
                "cost_micros": 0,
                "cost_basis": "zero local provider fee; hardware/electricity excluded",
                "usage": data.get("usage", {}),
                "finish_reason": data.get("choices", [{}])[0].get("finish_reason"),
            }
            out.write(json.dumps(record) + "\n")
            out.flush()
            print(
                f"{model} {task['partition']} {task['id']} HTTP {response.status_code} {elapsed:.0f}ms",
                flush=True,
            )
            if response.status_code not in (200, 429):
                raise RuntimeError(
                    "Inference failed; inspect raw result before resuming"
                )
print(
    "Collection finished. Test labels remain unopened until candidate selection is frozen."
)
