from panel import *
from app import decision,quality,selector
import numpy as np
from collections import Counter
paths=['routing_lab/'+p for p in ['independent.txt','qualify.txt','panel.py','study.py','common.py','research.json','build_registry.py']]+['backend/app/'+p for p in ['reviewed.json','decision.py','tools_local.py','selector.py','quality.py']]+['../runs/'+p for p in ['qualify.jsonl','models.txt','focus-protocol.txt','summary.json']]
paths+=['backend/app/instructions.py','routing_lab/focused.py','routing_lab/review.py','../runs/qualify-focus.jsonl']
from app.instructions import choose_reviewed,binary_request
lock={k:digest(k) for k in paths}
qs=list(panel('independent'))
reg=read(Path('backend/app/reviewed.json'))
if sys.argv[1]=='freeze':
    assert not (OUT/'independent-paired.jsonl').exists() and len(qs)==60
    from difflib import SequenceMatcher
    older=[*panel('qualify'),*panel('unseen'),*dev(),*read(D/'holdout.json')]
    for q in qs:
        text=lambda x:' '.join(m['content'] for m in x['messages']).lower()
        assert not tools.solve(q['messages']) and max(SequenceMatcher(None,text(q),text(o)).ratio() for o in older)<.85
        older.append(q)
    with (OUT/'focus-lock.json').open('x') as f: json.dump(lock,f,indent=2)
    sys.exit()
assert lock==read(OUT/'focus-lock.json')
if sys.argv[1]=='encode':
    print('texts='+json.dumps(['\n'.join(m['role']+': '+m['content'] for m in q['messages']) for q in qs]))
    print((D/'encode.py').read_text().split('print("""')[1].split('""")')[0])
    sys.exit()
vectors=[e for r in rows(OUT/'focus-vectors.jsonl') for e in r['embeddings']]
raw={(r['i'],r['name']):r for r in rows(OUT/'independent-paired.jsonl')}
assert len(raw)==120
pol=read(D/'research.json')
records=[]
for i,q in enumerate(qs):
    msgs=q['messages']
    results={m:raw[i,m] for m in [A,B]}
    passed_by={k:passed(q,v) for k,v in results.items()}
    t=time.perf_counter_ns()
    plan=choose_reviewed(msgs,reg,{A:0,B:0},"latency")
    us=(time.perf_counter_ns()-t)/1000
    task,labels=decision.describe(msgs) if binary_request(msgs) else ("general",())
    small=results[A]['answer'].strip().casefold()
    valid=small in [l.casefold() for l in labels]
    picked=plan['order'][0]
    routes=dict(strong=[B],fast=[A],rule=[A if len(msgs)==1 and len(msgs[0]['content'])<90 else B],
        smart=selector.route(msgs,[A,B])['order'][:1],
        semantic=quality.choose(pol,msgs,vectors[i],{A:0,B:0})['order'][:1],
        cascade=[A] if valid else [A,B],hybrid=[picked],
        oracle=[max(passed_by,key=passed_by.get)])
    entry=dict(i=i,task=task,us=us,valid=valid)
    for k,names in routes.items():
        name=names[-1] if names else None
        entry[k]=dict(model=name,ok=passed_by.get(name,0),calls=len(names),
                      avoidable=int(not name and any(passed_by.values())),
                      tokens=sum(results[m]['tokens'] for m in names),ms=sum(results[m]['ms'] for m in names))
    records.append(entry)
rng=np.random.default_rng(701)
idx=rng.integers(60,size=(10000,60))
def values(k,field):return np.array([r[k][field] for r in records])
def pct(x):return np.percentile(x,[2.5,97.5]).tolist()
def ci(x):return pct(x[idx].mean(1))
report={}
for k in routes:
    y=values(k,'ok')
    ms=values(k,'ms')
    counts=Counter(r[k]['model'] or 'decline' for r in records)
    n=60-counts['decline']
    report[k]=dict(correct=int(sum(y)),answered=n,coverage=n/60,accuracy=float(sum(y))/n if n else None,
        violations=int(n-sum(y)),avoidable=int(values(k,'avoidable').sum()),calls=int(values(k,'calls').sum()),
        distribution=counts,tokens=int(values(k,'tokens').sum()),ms=np.percentile(ms,[50,95,99]).tolist(),
        mean_ms=float(ms.mean()),accuracy_all_ci=ci(y),delta_ci=ci(y-values('strong','ok')),
        savings_ci=pct(1-ms[idx].sum(1)/values('strong','ms')[idx].sum(1)),
        groups=[int(y[:30].sum()),int(y[30:54].sum()),int(y[54:].sum())])
report['rank_us']=np.percentile([r['us'] for r in records],[50,95,99]).tolist()
(OUT/'outcomes.json').write_text(json.dumps(report,indent=2))
(OUT/'focused-trace.json').write_text(json.dumps(records,indent=2))
