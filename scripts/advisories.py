"""Check exact pinned Python versions against PyPI vulnerability disclosures."""

import json, urllib.request, concurrent.futures
from pathlib import Path


def query(line):
    name, version = line.split("==")
    try:
        with urllib.request.urlopen(
            f"https://pypi.org/pypi/{name}/{version}/json", timeout=12
        ) as r:
            return line, [
                v["id"]
                for v in json.load(r)["vulnerabilities"]
                if not v.get("withdrawn")
            ]
    except Exception as e:
        return line, {"unverified": type(e).__name__}


with concurrent.futures.ThreadPoolExecutor(5) as pool:
    result = dict(
        pool.map(
            query,
            [
                l.strip()
                for l in Path("backend/requirements.lock").read_text().splitlines()
                if "==" in l
            ],
        )
    )
print(json.dumps(result, indent=2))
raise SystemExit(int(any(result.values())))
