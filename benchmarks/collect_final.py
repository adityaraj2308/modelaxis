import json, sys, time, hashlib, secrets, os
from pathlib import Path
import httpx

D = Path("benchmarks/final")
E = Path(os.getenv("MX_EVIDENCE", "../proof"))
E.mkdir(exist_ok=True)
models = [
    "ollama/" + m for m in ["qwen2.5:1.5b", "gemma3:1b", "qwen2.5:3b", "llama3.2:3b"]
]


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def grade(r, a):
    if r["grader"] == "json":
        try:
            return int(
                json.dumps(json.loads(a), sort_keys=True)
                == json.dumps(json.loads(r["expected"]), sort_keys=True)
            )
        except ValueError:
            return 0
    return int(r["expected"].strip().casefold() == a.strip().casefold())


def session():
    c = httpx.Client(
        base_url=os.getenv("MX_API", "http://127.0.0.1:8510"),
        timeout=115,
        trust_env=False,
        headers={"Origin": "http://127.0.0.1:3501"},
    )
    r = c.post(
        "/api/auth/register",
        json=dict(
            workspace="Model lab",
            email=secrets.token_hex(12) + "@example.test",
            password=secrets.token_urlsafe(24),
        ),
    )
    r.raise_for_status()
    c.headers["X-Workspace-ID"] = r.json()["workspace_id"]
    return c


def collect(split):
    assert split in ("development", "test")
    if split == "test":
        assert (
            digest(D / "test.json")
            == json.loads((D / "protocol.json").read_bytes())["sha256"]
        )
        for name, h in json.loads((E / "decision-lock.json").read_bytes()).items():
            assert digest(name) == h, name
    rows = json.loads((D / (split + ".json")).read_bytes())
    out = E / (split + ".jsonl")
    done = (
        {(r["model"], r["id"]) for r in map(json.loads, out.read_text().splitlines())}
        if out.exists()
        else set()
    )
    c = session()
    with out.open("a", encoding="utf8") as fp:
        for model in models:
            for task in rows:
                if (model, task["id"]) in done:
                    continue
                t = time.perf_counter()
                r = c.post(
                    "/v1/chat/completions",
                    json=dict(
                        model=model,
                        temperature=0,
                        max_tokens=32,
                        messages=[dict(role="user", content=task["prompt"])],
                    ),
                )
                ms = (time.perf_counter() - t) * 1000
                if not r.is_success:
                    print(model, task["id"], r.status_code, r.text[:150], flush=True)
                r.raise_for_status()
                x = r.json()
                a = x["choices"][0]["message"]["content"]
                print(
                    json.dumps(
                        dict(
                            **task,
                            model=model,
                            answer=a,
                            quality=grade(task, a),
                            cost_micros=0,
                            latency_ms=ms,
                            usage=x["usage"],
                            request_id=x["modelaxis"]["request_id"],
                        )
                    ),
                    file=fp,
                    flush=True,
                )
    c.close()


if __name__ == "__main__":
    collect(sys.argv[1])
