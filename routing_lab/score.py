from final import *
from prepare import score
import sys
sys.path.insert(0,str(D.resolve()))
from replay import stats
from app.selector import route
from collections import Counter
import re
verify()
qs=read(D/'holdout.json')
plan=read(OUT/'locked-plan.json')
V=vectors('test')
raw=[dict(r,i=r['i']+20*i) for i in range(3) for j in range(3) for r in rows(OUT/f'fresh-{i}-{j}.jsonl')]
matrix={(r['i'],r['name']):r for r in raw}
assert len(matrix)==len(raw)==180
def valid(q,a):
    text=q['messages'][-1]['content'].lower()
    a=a.strip()
    if not a:return False
    if 'json' in text:
        try:return isinstance(json.loads(a),(dict,list))
        except ValueError:return False
    if 'digits only' in text:return a.isdigit()
    if 'yes or no' in text:return a.lower() in ('yes','no')
    if 'one word' in text or 'single word' in text:return len(a.split())==1
    return True

details=[]
overheads=[]
for i,q in enumerate(qs):
    t=time.perf_counter_ns()
    d=orders(q,V[i])
    overheads.append((time.perf_counter_ns()-t)/1000)
    assert d==plan[i]
    answers={k:matrix[i,k]['answer'] for k in names}
    grades={k:score(q,a) for k,a in answers.items()}
    feasible=[k for k in names if grades[k]]
    order=d['order']
    msgs=q['messages']
    fast=route(msgs,[A,B])['order'][0]
    policies={k:[k] for k in names}
    policies.update(smart=[fast],rule=[A if len(msgs)==1 and len(msgs[0]['content'])<=80 else B],
        semantic=order[:1],matched=[B] if order else [],
        selective=[B] if d['probabilities'][B]>=policy['threshold'] and d['similarity']>=policy['ood_min'] else [],
        agreement=[A,B] if answers[A].strip()==answers[B].strip() else [A,B,None],
        oracle=feasible[:1])
    attempts=[]
    for k in order[:2]:
        attempts.append(k)
        if valid(q,answers[k]):break
    else:attempts.append(None)
    policies['cascade']=attempts
    for threshold in [.5,.6,.65,.7,.75,.8,.85,.9,.95]:
        policies[str(threshold)]=choose(policy,msgs,V[i],dict.fromkeys(names,0),threshold=threshold)['order'][:1]
    record={}
    for strategy,ids in policies.items():
        k=ids[-1] if ids else None
        calls=[m for m in ids if m]
        record[strategy]=dict(chosen=k or 'decline',passed=grades.get(k,0),answered=int(k is not None),unnecessary=int(bool(feasible) and not k),calls=len(calls),
            ms=sum(matrix[i,m]['ms'] for m in calls),tokens=sum(matrix[i,m]['tokens'] for m in calls))
    details.append(record)
idx=np.random.default_rng(889).integers(30,size=(10000,30))
w=np.vstack([np.ones(60),np.repeat(np.eye(30)[idx].sum(1),2,axis=1)])
def ci(v):
    if not np.isfinite(v[0]):return None
    return [float(v[0]),*np.nanpercentile(v[1:],[2.5,97.5]).tolist()]
def vec(s,k):return np.array([r[s][k] for r in details])
report={}
for s in details[0]:
    ok,n,ms=[vec(s,k) for k in ['passed','answered','ms']]
    total=w@n
    acc=(w@ok)/np.where(total>0,total,np.nan)
    summary=dict(served=int(sum(n)),passed=int(sum(ok)),violations=int(sum(n-ok)),unnecessary=int(sum(vec(s,'unnecessary'))),
        accuracy=ci(acc),risk=ci(1-acc),coverage=ci(total/60),success=ci(w@ok/60),distribution=Counter(vec(s,'chosen')),
        calls=int(sum(vec(s,'calls'))),tokens=int(sum(vec(s,'tokens'))),mean_ms=ci(w@ms/60),percentiles=np.percentile(ms,[50,95,99]).tolist(),
        delta_success=ci(w@(ok-vec(B,'passed'))/60),delta_ms=ci(w@(ms-vec(B,'ms'))/60))
    report[s]=summary
    print(s,summary['served'],summary['passed'],summary['calls'],round(ms.mean()))
out=dict(strategies=report,rank_us=np.percentile(overheads,[50,95,99]).tolist(),calibration={},
         matched_delta=ci(w@(vec('semantic','passed')-vec('matched','passed'))/np.where(w@vec('semantic','answered')>0,w@vec('semantic','answered'),np.nan)),
         chat={k:int(vec(k,'passed')[28:36].sum()) for k in report})
for name in names:
    y=vec(name,'passed')
    out['calibration'][name]=stats(np.array([r['probabilities'][name] for r in plan]),y)
    out['calibration'][name]['constant_brier']=float(np.mean((policy['models'][name]['prior']-y)**2))
    out['calibration'][name]['by_family']={q['family']:int(y[i:i+2].sum()) for i,q in enumerate(qs) if i%2==0}
(OUT/'summary.json').write_text(json.dumps(out,indent=2,allow_nan=False))
(OUT/'decisions.json').write_text(json.dumps(details,indent=2))
