from panel import *
from app.instructions import instruction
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
                msgs = [dict(role="system", content=instruction(q["messages"],name))] + q["messages"]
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
    split=sys.argv[1]
    if split=="independent":
        for k,h in read(OUT/"focus-lock.json").items():
            if digest(k)!=h:raise ValueError(k)
    collect(list(panel(split)),[A,B],OUT/(split+"-paired.jsonl"))
