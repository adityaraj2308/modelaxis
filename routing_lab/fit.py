from common import *
from prepare import vectors, dataset, np
from app.quality import vector, forecast, choose
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits
import ast

names = [A, B, L]
qs = dev()
Y = dataset()
V = vectors("dev")
X = np.stack([vector(q["messages"], v) for q, v in zip(qs, V, strict=True)])
groups = sorted(set(q["family"] for q in qs))
np.random.default_rng(366).shuffle(groups)
split = [groups.index(q["family"]) % 5 for q in qs]
train, val, cal = [
    np.array([i for i, k in enumerate(split) if k in keys])
    for keys in [(0, 1, 2), (3,), (4,)]
]
versions = {k: h for k, h, _ in ast.literal_eval((OUT / "models.txt").read_text())}


def fit(method, subset):
    policy = dict(
        schema=1,
        version="semantic-1",
        floor=0.7,
        method=method,
        models={},
        examples=X[subset].round(7).tolist(),
        threshold=0.7,
        ood_min=0.12,
        encoder=versions["all-minilm:latest"],
    )
    for j, name in enumerate(names):
        y = Y[subset, j, 0]
        record = policy["models"][name] = dict(
            digest=versions[name.split("/", 1)[1]],
            prior=float(y.mean()),
            labels=y.tolist(),
            context=2048,
            qualified=False,
            median_ms=float(np.median(Y[subset, j, 1])),
            p95_ms=float(np.percentile(Y[subset, j, 1], 95)),
            calibration=[1, 0],
        )
        if method in ["semantic", "hybrid", "keywords"]:
            scale = np.ones(X.shape[1])
            if method == "semantic":
                scale[384:] = 0
            if method == "keywords":
                scale[:384] = 0
            if method == "hybrid":
                scale[384:] = 0.35
            clf = LogisticRegression(C=2).fit(X[subset] * scale, y)
            record.update(
                coef=(clf.coef_[0] * scale).tolist(), intercept=clf.intercept_[0]
            )
    return policy


def predict(p, idx):
    return np.array(
        [list(forecast(p, qs[i]["messages"], V[i])[0].values()) for i in idx]
    )


with threadpool_limits(1):
    report = dict(
        train=train.tolist(),
        validation=val.tolist(),
        calibration=cal.tolist(),
        brier={},
    )
    for method in ["constant", "retrieval", "keywords", "semantic", "hybrid"]:
        scores = predict(fit(method, train), val)
        report["brier"][method] = np.mean((scores - Y[val, :, 0]) ** 2, 0).tolist()
    # Ensemble-free per-model choice using the shared validation score.
    best = min(report["brier"], key=lambda k: sum(report["brier"][k]))
    p = fit(best, np.r_[train, val])
    raw = predict(p, cal)

    # Shrink held-out residual log-odds towards no change with 10 pseudo-observations.
    def logit(x):
        return np.log(x / (1 - x))

    for j, m in enumerate(p["models"].values()):
        v = raw[:, j].mean()
        m["calibration"] = [
            1,
            float(logit((Y[cal, j, 0].sum() + 10 * v) / (len(cal) + 10)) - logit(v)),
        ]
        m["calibration_n"] = len(cal)
        m["development_rate"] = float(Y[:, j, 0].mean())
    report["selected"] = best
    report["calibrated_rate"] = predict(p, cal).mean(0).tolist()
    report["observed"] = Y[cal, :, 0].mean(0).tolist()
    report["curve"] = []
    for t in [0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9]:
        picked = [
            choose(p, qs[i]["messages"], V[i], dict.fromkeys(names, 0), threshold=t)[
                "order"
            ]
            for i in cal
        ]
        outcome = [Y[i, names.index(a[0]), 0] for i, a in zip(cal, picked) if a]
        report["curve"].append([t, len(outcome), sum(outcome)])
    p["threshold"] = max(
        [t for t, n, s in report["curve"] if n >= 0.8 * len(cal) and s / n > 0.9]
        or [0.7]
    )
    report["profiles"] = {
        n: [
            Y[:, j, 0].sum(),
            np.median(Y[:, j, 1]),
            np.percentile(Y[:, j, 1], 95),
            Y[:, j, 2].sum(),
        ]
        for j, n in enumerate(names)
    }
    (OUT / "development.json").write_text(json.dumps(report, indent=2))
    (D / "research.json").write_text(json.dumps(p, sort_keys=True))
    print(best, report["brier"], report["curve"], report["observed"])
