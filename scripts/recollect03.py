"""Run from repository root against the loopback lab. Preserve the original evidence."""

from pathlib import Path
import json, shutil, sys, subprocess, tempfile
import httpx

root = Path.cwd()
runs = root / "local-evidence"
runs.mkdir(exist_ok=True)
run = Path(tempfile.mkdtemp(prefix="pass03-", dir=runs))
print("Writing to", run, flush=True)
for src in ["benchmarks", "backend/app"]:
    shutil.copytree(
        root / src,
        run / src,
        ignore=shutil.ignore_patterns("__pycache__", "*.env", "*.db", "results-v3"),
    )
(run / "pass03").mkdir()
shutil.copyfile("pass03/freeze.json", run / "pass03/freeze.json")
with httpx.Client(base_url="http://127.0.0.1:11439", trust_env=False) as client:
    tags = client.get("/api/tags").raise_for_status().json()
expected = {
    m["name"]: m["digest"]
    for m in json.loads(Path("pass03/models.json").read_bytes())["models"]
}
actual = {m["name"]: m["digest"] for m in tags["models"]}
if any(actual.get(n) != h for n, h in expected.items()):
    raise SystemExit(
        "Model digest mismatch. Use a separate versioned study for changed weights."
    )
(run / "pass03/models.json").write_text(json.dumps(tags))
for cmd in [
    "collect03.py dev",
    "fit03.py",
    "lock03.py",
    "collect03.py blind",
    "score03.py",
    "preview03.py",
]:
    script, *args = cmd.split()
    subprocess.run([sys.executable, "benchmarks/" + script, *args], cwd=run, check=True)
