"""Run from source root after exporting only the public local CA certificate."""

import ssl
import httpx

with httpx.Client(
    verify=ssl.create_default_context(cafile="../root.crt"), trust_env=False, timeout=20
) as c:
    for route, expected in [
        ("/", 200),
        ("/auth", 200),
        ("/backend/metrics", 404),
        ("/metrics", 404),
        ("/backend/health/ready", 404),
    ]:
        r = c.get("https://localhost:20443" + route)
        print(route, r.status_code)
        assert r.status_code == expected
    db = c.get("http://127.0.0.1:20502/api/health").json()["database"]
    print("Grafana database", db)
    assert db == "ok"
    targets = c.get("http://127.0.0.1:20590/api/v1/targets").json()["data"][
        "activeTargets"
    ]
    print([(t["labels"]["job"], t["health"]) for t in targets])
    assert targets and all(t["health"] == "up" for t in targets)
