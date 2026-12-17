"""Replay already published prompts through the actual Smart HTTP route, never tune on them."""
from panel import *
import numpy as np

qs=list(panel("independent"))
path=OUT/"live-smart.jsonl"
done=rows(path)
assert [r["i"] for r in done]==list(range(len(done)))
with path.open("a",encoding="utf8") as f:
    for i,q in enumerate(qs):
        if i<len(done):continue
        if i==len(done) or i==30:c=session()
        pref=("balanced","quality","cost","latency")[i%4]
        start=time.perf_counter()
        r=c.post("/v1/chat/completions",json=dict(model="smart",preference=pref,
            messages=q["messages"],temperature=0,max_tokens=96))
        ms=(time.perf_counter()-start)*1000
        r.raise_for_status()
        d=r.json()
        reason=json.loads(d["modelaxis"]["explanation"])
        assert d["model"]==reason["selected"]==B and reason["preference"]==pref
        row=dict(i=i,ms=ms,answer=d["choices"][0]["message"]["content"],
                 tokens=d["usage"]["total_tokens"],decision=reason)
        row["pass"]=passed(q,row)
        print(json.dumps(row),file=f,flush=True)
rs=rows(path)
print("served",len(rs),"pass",sum(r["pass"] for r in rs),"tokens",sum(r["tokens"] for r in rs),
      "ms",np.percentile([r["ms"] for r in rs],[50,95,99]))
