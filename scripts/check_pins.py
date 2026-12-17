"""Public PyPI advisory snapshot for exact release pins. Run from modelaxis."""
import concurrent.futures
import json
import re
from pathlib import Path
import httpx


def check(pin):
    if not re.fullmatch(r"[A-Za-z0-9._-]+==[A-Za-z0-9._+-]+", pin):
        raise ValueError("Expected exact public package pin")
    name, version = pin.split("==")
    try:
        response = httpx.get(f"https://pypi.org/pypi/{name}/{version}/json", timeout=15)
        response.raise_for_status()
        return [v["id"] for v in response.json()["vulnerabilities"] if not v.get("withdrawn")]
    except (httpx.HTTPError, ValueError, KeyError):
        return ["unverified"]


if __name__ == "__main__":
    pins = [line.strip() for line in Path("backend/requirements.lock").read_text().splitlines() if line.strip()]
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        data = dict(zip(pins, pool.map(check, pins), strict=True))
    print(json.dumps(data, indent=2))
    if any(data.values()):
        raise SystemExit(1)
