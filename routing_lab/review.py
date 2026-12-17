from panel import *
import ast,numpy as np
from app.decision import describe,lower

def build():
    tags={"ollama/"+k:v for k,v,_ in ast.literal_eval((OUT/"models.txt").read_text())}
    questions=list(panel("qualify"))
    records=[r for m,f in ((A,"qualify"),(B,"qualify-focus")) for r in rows(OUT/(f+".jsonl")) if r["name"]==m]
    prior=read(OUT/"summary.json")["strategies"]
    registry={}
    for name in (A,B,L):
        s=prior[name]
        tasks={"general":[s["passed"],s["served"]]}
        samples=[r for r in records if r['name']==name and describe(questions[r['i']]['messages'])[0]=='binary']
        if samples:
            tasks["binary"]=[sum(passed(questions[r["i"]],r) for r in samples),len(samples)]
        registry[name]=dict(tasks=tasks,digest=tags[name],context=2048,qualified=True,
             median_ms=s["percentiles"][0],p95_ms=s["percentiles"][1],
             binary_ms=np.percentile([r["ms"] for r in samples],[50,95]).tolist() if samples else None,
             evidence="runs/summary.json + runs/qualify*.jsonl",reliability=None)
    return registry

if __name__=="__main__":
    for k,r in build().items(): print(k,r["tasks"],[lower(*x) for x in r["tasks"].values()])
    Path("backend/app/reviewed.json").write_text(json.dumps(build(),indent=2))
