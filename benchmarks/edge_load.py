"""Real HTTPS + accounting path. Exact tools only, no simulated or actual model."""

from matrix import E, session, time, json
import ssl, httpx, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np


def request(i):
    t = time.perf_counter()
    r = c.post(
        "/v1/chat/completions",
        json=dict(
            model="local-smart",
            temperature=0,
            max_tokens=32,
            messages=[dict(role="user", content=f"Compute {i} + 935.")],
        ),
    )
    ok = (
        r.status_code == 200
        and r.json()["model"] == "modelaxis/exact"
        and r.json()["choices"][0]["message"]["content"] == str(i + 935)
    )
    return dict(status=r.status_code, ok=ok, ms=1000 * (time.perf_counter() - t))


results = []
for n in (1, 8, 16):
    c = session()
    if "--ipv4" in sys.argv:
        original = c
        c = httpx.Client(
            base_url="https://localhost:20443",
            headers=original.headers,
            cookies=original.cookies,
            transport=httpx.HTTPTransport(
                local_address="127.0.0.1",
                verify=ssl.create_default_context(cafile="../root.crt"),
            ),
            timeout=145,
        )
        original.close()
        c.get("/auth").raise_for_status()
    start = time.perf_counter()
    with ThreadPoolExecutor(n) as pool:
        rows = list(pool.map(request, range(48)))
    wall = time.perf_counter() - start
    c.close()
    entry = dict(
        concurrency=n,
        requests_per_second=len(rows) / wall,
        errors=sum(not r["ok"] for r in rows),
        ms=np.percentile([r["ms"] for r in rows], [50, 95, 99]).tolist(),
    )
    print(entry)
    results.append(dict(**entry, rows=rows))
(E / ("ipv4.json" if "--ipv4" in sys.argv else "edge-load.json")).write_text(
    json.dumps(results, indent=2)
)
