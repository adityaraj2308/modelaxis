"""Counterbalanced local model panel with append-only results."""

from transfer import (
    tools,
    mixed,
    tasks,
    transfer,
    grade,
    session,
    json,
    time,
    sys,
    digest,
    E,
)
from pathlib import Path

A, B, C = mixed.FAST, tools.MODEL, "ollama/gemma3:1b"
D = Path("benchmarks/panel")
R = Path("../results")


def cases(split):
    if split == "train":
        return list(tasks())
    out = []
    for i, line in enumerate(
        (D / (split + ".txt")).read_text(encoding="utf8").splitlines()
    ):
        family, kind, v, t = line.split("|")
        out.append(
            dict(
                id=i,
                family=family,
                kind=kind,
                expected=t,
                messages=[
                    dict(role="assistant" if j % 2 else "user", content=m)
                    for j, m in enumerate(v.split(">>"))
                ],
            )
        )
    return out


def run(split):
    path = R / (split + ".jsonl")
    if split == "test":
        for k, h in json.loads((R / "lock.json").read_bytes()).items():
            assert digest(k) == h, k
    seen = (
        {
            (r["id"], r["candidate"])
            for r in map(json.loads, path.read_bytes().splitlines())
        }
        if path.exists()
        else set()
    )
    client = session()
    with path.open("a", encoding="utf8") as f:
        for q in cases(split):
            names = [A, C] if split == "train" else [A, B]
            if q["kind"] == "exact":
                continue
            if q["id"] % 2:
                names.reverse()
            for name in names:
                if (q["id"], name) in seen:
                    continue
                body = dict(
                    messages=[dict(role="system", content=tools.SYSTEM)]
                    + q["messages"],
                    temperature=0,
                    max_tokens=96,
                    model=name,
                )
                while True:
                    start = time.perf_counter()
                    res = client.post("/v1/chat/completions", json=body)
                    ms = (time.perf_counter() - start) * 1000
                    if res.status_code != 429:
                        break
                    time.sleep(61)
                if res.status_code != 200:
                    print(res.status_code, res.text[:140], flush=True)
                res.raise_for_status()
                data = res.json()
                print(
                    json.dumps(
                        dict(
                            id=q["id"],
                            candidate=name,
                            ms=ms,
                            choices=data["choices"],
                            usage=data["usage"],
                        )
                    ),
                    file=f,
                    flush=True,
                )
    client.close()


if __name__ == "__main__":
    run(sys.argv[1])
