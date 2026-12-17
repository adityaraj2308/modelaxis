"""Pipe emitted Python into the local API container. No external endpoint or answer data."""

from common import *

qs = dev() if sys.argv[1] == "dev" else read(D / "holdout.json")
prompts = [
    "\n".join(m["role"] + ": " + m["content"] for m in q["messages"]) for q in qs
]
print("texts=" + json.dumps(prompts, ensure_ascii=True))
print("""
import httpx,json,time,sys
with httpx.Client(base_url="http://ollama:11434",timeout=120,trust_env=False) as c:
    for i in range(0,len(texts),8):
        start=time.perf_counter()
        r=c.post('/api/embed',json=dict(model='all-minilm',input=texts[i:i+8],truncate=False))
        r.raise_for_status()
        print(json.dumps(dict(ms=(time.perf_counter()-start)*1000,embeddings=r.json()['embeddings'])),flush=True)
""")
