"""Build reviewed deployment data separately from frozen candidate profiles."""
from panel import *
from app.decision import lower
report=read(OUT/'outcomes.json')
reg=read(D.parent/'backend/app/reviewed.json')
# The only approved release role is the predeclared strongest baseline.
# Future candidates require their own independent qualification and code review.
v=report['strong']
if (v['answered']!=60 or v['accuracy']<=.90 or v['distribution']!={B:60}
        or any(lower(w,n)<.7 for w,n in ((v['groups'][0],30),(sum(v['groups'][1:]),30)))):
    raise SystemExit('No baseline approved')
for name,rec in reg.items():
    rec['qualified']=name==B
    rec['evidence']='runs/outcomes.json + runs/independent-paired.jsonl' if name==B else 'Research only'
    if name==B:
        rec['tasks']={'binary':[v['groups'][0],30],'general':[sum(v['groups'][1:]),30]}
        import numpy as np
        rows0=rows(OUT/'independent-paired.jsonl')
        rec["binary_ms"], general=[np.percentile([r["ms"] for r in rows0 if r["name"]==B and start<=r['i']<start+30],[50,95]).tolist() for start in (0,30)]
        rec['median_ms'],rec['p95_ms']=general
path=Path("backend/app/approved.json")
path.write_bytes(json.dumps(reg,sort_keys=True,indent=2).encode())
print(digest(path))
