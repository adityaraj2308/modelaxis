from duel import A, B, C, E, R, grade, cases, transfer, json
import numpy as np


def panel(split):
    paths = [R / (split + ".jsonl")]
    if split == "train":
        paths.append(E / "qualification.jsonl")
    if split == "validation":
        paths = [E / "transfer.jsonl"]
    rows = {
        (r["id"], r["candidate"]): r
        for p in paths
        for r in map(json.loads, p.read_bytes().splitlines())
    }
    qs = list(transfer()) if split == "validation" else cases(split)
    names = [A, B, C] if split == "train" else [A, B]
    for q in qs:
        if q["kind"] == "exact":
            continue
        rs = [rows[q["id"], m] for m in names]
        yield q, [grade(q, r["choices"][0]["message"]["content"]) for r in rs], rs


if __name__ == "__main__":
    for split in ("validation", "train", "calibration"):
        rows = list(panel(split))
        y = np.array([v for _, v, _ in rows])
        print(
            split,
            len(y),
            y.sum(0),
            y.max(1).sum(),
            np.median([[r["ms"] for r in rs] for _, _, rs in rows], axis=0),
        )
        for q, v, _ in rows:
            print(q["family"], "".join(map(str, v)), end=" ")
        print()
