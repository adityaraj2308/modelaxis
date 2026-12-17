from pathlib import Path
import httpx,hashlib
root=Path('../public')
root.mkdir(exist_ok=True)
commit='274ce7b1466eee99e239ea948e3e6bf1d39ef468'
for name in ['train','id_test','ood_test']:
    url=f'https://huggingface.co/datasets/Newbeing/PACE-LLMRouterBench/resolve/{commit}/data/{name}_perf.csv'
    r=httpx.get(url,follow_redirects=True,timeout=120)
    if r.status_code!=200:raise RuntimeError(r.status_code)
    print(name,len(r.content),hashlib.sha256(r.content).hexdigest(),flush=True)
    (root/(name+'.csv')).write_bytes(r.content)
