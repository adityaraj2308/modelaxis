"""Only run against your isolated local ModelAxis lab on 8502."""

import json, secrets, threading, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import httpx

lab = "http://127.0.0.1:8502"


def account(c):
    resp = c.post(
        "/api/auth/register",
        json={
            "email": secrets.token_hex(10) + "@example.test",
            "workspace": "Admission lab",
            "password": secrets.token_urlsafe(24),
        },
    )
    resp.raise_for_status()
    return "/api/workspaces/" + resp.json()["workspace_id"]


def session():
    return httpx.Client(
        base_url=lab,
        headers={"Origin": "http://127.0.0.1:3501"},
        timeout=100,
        trust_env=False,
    )


results = {}
with session() as a, session() as b, session() as client:
    url = account(a)
    other = account(b)
    assert b.get(url + "/logs").status_code == 403
    key = a.post(url + "/keys", json={"name": "Probe"}).json()
    client.headers["Authorization"] = "Bearer " + key["key"]
    try:
        assert client.get(other + "/logs").status_code == 403
        results["tenant_and_api_scope"] = "blocked"
        gate = threading.Barrier(6, timeout=15)
        body = dict(
            model="ollama/qwen2.5:0.5b",
            temperature=0,
            max_tokens=12,
            messages=[dict(role="user", content="Return the word amber.")],
        )

        def send():
            return client.post(
                "/v1/chat/completions", headers={"Idempotency-Key": "run-1"}, json=body
            )

        def attempt(_):
            gate.wait()
            t = time.perf_counter()
            r = send()
            return dict(
                status=r.status_code,
                request=r.json().get("modelaxis", {}).get("request_id"),
                ms=(time.perf_counter() - t) * 1000,
            )

        with ThreadPoolExecutor(6) as pool:
            results["race"] = list(pool.map(attempt, range(6)))
        ids = set(r["request"] for r in results["race"] if r["status"] == 200)
        assert len(ids) == 1 and all(r["status"] in (200, 409) for r in results["race"])
        assert send().json()["modelaxis"]["request_id"] in ids
        body["max_tokens"] = 13
        assert send().status_code == 409
        assert len(a.get(url + "/logs").json()) == 1
        results["exactly_one_log_and_replay"] = True
    finally:
        assert a.delete(url + "/keys/" + key["id"]).status_code == 204
    assert client.get("/v1/models").status_code == 401
    results["revoked"] = True
Path("../proof/controls.json").write_text(json.dumps(results, indent=2))
print("PASS")

