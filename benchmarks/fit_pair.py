from explore import panel, np, json, R, A, B
from app.selector import features, advantage
from sklearn.linear_model import Ridge
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import KNeighborsRegressor
from pathlib import Path


def data(split):
    rows = list(panel(split))
    return (
        np.array([features(q["messages"]) for q, _, _ in rows]),
        np.array([v[:2] for _, v, _ in rows]),
        [" ".join(m["content"] for m in q["messages"]) for q, _, _ in rows],
        np.array([[r["ms"] for r in rs[:2]] for _, _, rs in rows]),
    )


x, y, t, m = data("train")
v, z, u, l = data("validation")
diff = y[:, 0] - y[:, 1]
print(
    "train oracle",
    y.max(1).sum(),
    "strong only",
    sum(diff < 0),
    "fast only",
    sum(diff > 0),
)
vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 4))
a = vec.fit_transform(t)
pred = {
    "fixed": np.full(len(v), -1),
    "fast": np.ones(len(v)),
    "neighbors": KNeighborsRegressor(5, metric="cosine", weights="distance")
    .fit(a, diff)
    .predict(vec.transform(u)),
    "boost": GradientBoostingRegressor(n_estimators=25, max_depth=2, random_state=13)
    .fit(x, diff)
    .predict(v),
}
for c in [1, 4, 16]:
    model = Ridge(alpha=c).fit(x, diff)
    pred[str(c)] = model.predict(v)
    (R / f"weights{c}.json").write_text(json.dumps([model.intercept_, *model.coef_]))
for name, scores in pred.items():
    for bonus in [0, 0.1, 0.2]:
        col = (scores + bonus < 0).astype(int)
        indices = (np.arange(len(z)), col)
        print(
            name,
            bonus,
            "fast",
            sum(col == 0),
            "pass",
            sum(z[indices]),
            "ms",
            int(sum(l[indices])),
        )
