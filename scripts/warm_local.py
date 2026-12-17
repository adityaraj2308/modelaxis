"""Run inside the API container of the local-model profile only."""

import time
import httpx
from app.selector import MODEL, FAST

with httpx.Client(
    base_url="http://ollama:11434", trust_env=False, timeout=150
) as client:
    for name in (MODEL, FAST):
        start = time.monotonic()
        r = client.post(
            "/api/generate",
            json=dict(model=name.split("/", 1)[1], stream=False, keep_alive="15m"),
        )
        r.raise_for_status()
        assert r.json()["done"]
        print(name, round(time.monotonic() - start, 3))
    loaded = {m["name"] for m in client.get("/api/ps").json()["models"]}
    assert all(n.split("/", 1)[1] in loaded for n in (MODEL, FAST)), loaded
