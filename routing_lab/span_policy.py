from span import *
import numpy as np
split=sys.argv[1]
data={(r['id'],r['model']):r for r in rows(OUT/f'span-{split}.jsonl')}
report={}
for mode in ('fast','strong','span','short','oracle'):
    stats=[]
    for q in (questions()[:24] if split=='dev' else questions()[24::2]):
        a,b=[data[q['id'],m] for m in (A,B)]
        t=time.perf_counter_ns()
        s=a['answer'].strip()
        valid=bool(s) and s.casefold() in q['context'].casefold()
        use=mode=='fast' or (valid and (mode=='span' or (mode=='short' and len(s.split())<=6)))
        overhead=(time.perf_counter_ns()-t)/1000
        if mode=='oracle':use=grade_span(q,s)>=grade_span(q,b['answer'])
        r=a if use else b
        extra=not use and mode in ('span','short')
        f=grade_span(q,r['answer'])
        stats.append([f>=.7,f,use,1+extra,r['tokens']+extra*a['tokens'],r['ms']+extra*a['ms']+overhead/1000,overhead])
    report[mode]=np.array(stats)
rng=np.random.default_rng(271)
idx=rng.integers(len(stats),size=(10000,len(stats)))
def ci(x):return np.percentile(x[idx].mean(axis=1),[2.5,97.5]).tolist()
out={}
for k,v in report.items():
    delta=v-report['strong']
    out[k]=dict(means=v.mean(axis=0).tolist(),ms=np.percentile(v[:,5],[50,95,99]).tolist(),accuracy_ci=ci(v[:,0]),delta_accuracy=ci(delta[:,0]),delta_ms=ci(delta[:,5]))
    print(k,v.sum(axis=0).round(2))
(OUT/f'span-{split}.json').write_text(json.dumps(out,indent=2))
