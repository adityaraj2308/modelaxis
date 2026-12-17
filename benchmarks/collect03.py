import json, hashlib, time, secrets, sys
from pathlib import Path
import httpx

root = Path("pass03")
phase = sys.argv[1]
assert phase in ("dev", "blind")
models = [
    "ollama/" + x for x in ("qwen2.5:0.5b", "qwen2.5:1.5b", "gemma3:1b", "qwen2.5:3b")
]


def connect():
    c = httpx.Client(
        base_url="http://127.0.0.1:8502",
        headers={"Origin": "http://127.0.0.1:3501"},
        trust_env=False,
        timeout=110,
    )
    r = c.post(
        "/api/auth/register",
        json=dict(
            email=f"pass03-{secrets.token_hex(8)}@example.test",
            password=secrets.token_urlsafe(22),
            workspace="Verification lab",
        ),
    )
    r.raise_for_status()
    c.headers["X-Workspace-ID"] = r.json()["workspace_id"]
    return c


raw = Path("benchmarks/data/blind03.json").read_bytes()
assert (
    hashlib.sha256(raw).hexdigest()
    == json.loads((root / "freeze.json").read_text())["sha256"]
)
tasks = json.loads(raw)
if phase == "dev":
    tasks = [
        dict(
            id="old-" + str(i),
            family=x["group_id"],
            prompt=x["prompt"],
            expected=x["expected"],
        )
        for i, x in enumerate(
            json.loads(Path("benchmarks/data/probe.json").read_bytes())
        )
    ]
    for i, line in enumerate(
        Path("benchmarks/data/development03.txt").read_text().splitlines()
    ):
        q, a = line.split("|")
        tasks.append(
            dict(
                id=f"fresh-{i}",
                family=f"unit-{i}",
                prompt=q + " Output the answer only, without punctuation.",
                expected=a,
            )
        )
else:
    lock = json.loads((root / "lock.json").read_bytes())
    for f, h in lock.items():
        assert hashlib.sha256(Path(f).read_bytes()).hexdigest() == h
out = root / (phase + ".jsonl")
seen = (
    {(x["model"], x["id"]) for x in map(json.loads, out.read_text().splitlines())}
    if out.exists()
    else set()
)
if __name__ == "__main__":
    from contextlib import closing

    with closing(connect()) as client, out.open("a", encoding="utf8") as fp:
        for model in models:
            for task in tasks:
                if (model, task["id"]) in seen:
                    continue
                start = time.perf_counter()
                r = client.post(
                    "/v1/chat/completions",
                    json=dict(
                        model=model,
                        messages=[dict(role="user", content=task["prompt"])],
                        temperature=0,
                        max_tokens=24,
                    ),
                )
                if not r.is_success:
                    print(r.status_code, r.text[:200], flush=True)
                r.raise_for_status()
                data = r.json()
                answer = data["choices"][0]["message"]["content"]
                print(
                    json.dumps(
                        dict(
                            **task,
                            model=model,
                            answer=answer,
                            quality=int(
                                answer.strip().casefold() == task["expected"].casefold()
                            ),
                            cost_micros=0,
                            latency_ms=(time.perf_counter() - start) * 1000,
                            usage=data.get("usage"),
                            request_id=data["modelaxis"]["request_id"],
                        )
                    ),
                    file=fp,
                    flush=True,
                )
