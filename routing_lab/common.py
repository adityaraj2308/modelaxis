import json, sys, time, hashlib
from pathlib import Path

sys.path.insert(0, "benchmarks")
from duel import cases, session, grade, A, B, tools, transfer, E, R
from transfer import digest

L = "ollama/llama3.2:3b"
OUT = Path("../runs")
D = Path("routing_lab")


def read(p):
    return json.loads(p.read_bytes())


def rows(p):
    return list(map(json.loads, p.read_bytes().splitlines())) if p.exists() else []


def dev():
    return [
        q
        for q in cases("train")
        + list(transfer())
        + cases("calibration")
        + cases("test")
        if q["kind"] != "exact" and tools.solve(q["messages"]) is None
    ]


def collect(qs, names, path):
    seen = {(x["i"], x["name"]) for x in rows(path)}
    clients = {}
    with path.open("a", encoding="utf8") as f:
        for i, q in enumerate(qs):
            for name in names if i % 2 == 0 else names[::-1]:
                if (i, name) in seen:
                    continue
                if name not in clients:
                    clients[name] = session()
                msgs = [dict(role="system", content=tools.SYSTEM)] + q["messages"]
                body = dict(model=name, messages=msgs, max_tokens=96, temperature=0)
                while True:
                    start = time.perf_counter()
                    r = clients[name].post("/v1/chat/completions", json=body)
                    ms = 1000 * (time.perf_counter() - start)
                    if r.status_code != 429:
                        break
                    time.sleep(61)
                if r.status_code != 200:
                    print(r.status_code, r.text[:140], flush=True)
                r.raise_for_status()
                d = r.json()
                assert d["model"] == name
                print(
                    json.dumps(
                        dict(
                            i=i,
                            name=name,
                            ms=ms,
                            answer=d["choices"][0]["message"]["content"],
                            tokens=d["usage"]["total_tokens"],
                        )
                    ),
                    file=f,
                    flush=True,
                )


if __name__ == "__main__":
    collect(dev(), [L], OUT / "llama.jsonl")
