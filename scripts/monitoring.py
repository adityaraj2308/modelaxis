"""Create a local metrics token shared by the API and Prometheus, without printing it."""

import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
env = root / ".env"
if not env.exists():
    raise SystemExit("Run scripts/configure.py first")
values = dict(
    line.split("=", 1)
    for line in env.read_text().splitlines()
    if "=" in line and not line.startswith("#")
)
token = values.get("METRICS_TOKEN") or secrets.token_urlsafe(32)
if not values.get("METRICS_TOKEN"):
    with env.open("a") as out:
        out.write("\nMETRICS_TOKEN=" + token + "\n")
directory = root / ".secrets"
directory.mkdir(exist_ok=True)
(directory / "metrics_token").write_text(token)
print(
    "Monitoring token configured. Restart the API, then start the monitoring profile."
)
