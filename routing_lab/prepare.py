from common import *
import numpy as np, re
from difflib import SequenceMatcher


def text(q):
    return " ".join(x["content"].lower() for x in q["messages"])


def score(q, value):
    if q["expected"] == "@cc":
        return int(bool(re.fullmatch(r"c[a-z]+ c[a-z]+", value.strip(), re.I)))
    return grade(q, value)


def vectors(group):
    return np.array(
        [e for r in rows(OUT / (group + "-vectors.jsonl")) for e in r["embeddings"]]
    )


def dataset():
    llama = rows(OUT / "llama.jsonl")
    data = []
    for qs, files in [
        (cases("train"), [R / "train.jsonl", E / "qualification.jsonl"]),
        (list(transfer()), [E / "transfer.jsonl"]),
        (cases("calibration"), [R / "calibration.jsonl"]),
        (cases("test"), [R / "test.jsonl"]),
    ]:
        panel = {(r["id"], r["candidate"]): r for f in files for r in rows(f)}
        for q in qs:
            if q["kind"] == "exact" or tools.solve(q["messages"]) is not None:
                continue
            arr = []
            for name in [A, B]:
                r = panel[q["id"], name]
                arr.append(
                    (
                        score(q, r["choices"][0]["message"]["content"]),
                        r["ms"],
                        r["usage"]["total_tokens"],
                    )
                )
            r = llama[len(data)]
            assert r["i"] == len(data)
            arr.append((score(q, r["answer"]), r["ms"], r["tokens"]))
            data.append(arr)
    return np.array(data)


if __name__ == "__main__":
    prior = list(map(text, dev()))
    test = []
    for i, line in enumerate((D / "fresh.txt").read_text(encoding="utf8").splitlines()):
        family, v, target = line.split("|")
        messages = [
            dict(role="assistant" if j % 2 else "user", content=m)
            for j, m in enumerate(v.split(">>"))
        ]
        q = dict(
            id=i,
            family=family,
            kind="summary" if family == "compress_change" else "language",
            messages=messages,
            expected=target,
        )
        assert tools.solve(messages) is None
        assert max(SequenceMatcher(None, text(q), p).ratio() for p in prior) < 0.86
        prior.append(text(q))
        test.append(q)
    (D / "holdout.json").write_text(json.dumps(test, indent=2))
    data = dataset()
    print(
        "passes",
        data[:, :, 0].sum(0),
        "oracle",
        data[:, :, 0].max(1).sum(),
        "median",
        np.median(data[:, :, 1], 0),
        "vectors",
        vectors("dev").shape,
    )
