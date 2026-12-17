import os, json

os.environ["MX_API"] = "http://127.0.0.1:8502"
from collect_final import session, E

c = session()
d = session()
results = {}


def run(name, text, client=c, **kw):
    payload = dict(
        model="ollama/qwen2.5:1.5b",
        max_tokens=12,
        messages=[dict(role="user", content=text)],
        temperature=0,
        privacy="public",
        semantic_cache=True,
    )
    payload.update(kw)
    r = client.post("/v1/chat/completions", json=payload)
    r.raise_for_status()
    results[name] = r.json()["modelaxis"]
    (E / "reuse.json").write_text(json.dumps(results, indent=2))


s = "Explain the purpose of database transactions in simple terms"
run("cold", s)
run("polite", "Please " + s.lower())
run("repeat", s)
run("private", s, privacy="private")
run("other", s, d)
run("exact_fill", s, semantic_cache=False, cache=True)
run("exact_hit", s, semantic_cache=False, cache=True)
assert not any(
    results[k]["cache_hit"] for k in ["cold", "other", "private", "exact_fill"]
)
assert (
    results["repeat"]["cache_type"] == "semantic" and results["exact_hit"]["cache_hit"]
)
