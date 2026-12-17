"""Pinned external panel. Never load remote weights or use provider outputs as features."""
import csv,json,hashlib,re,time
from pathlib import Path
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import NearestNeighbors
from sklearn.decomposition import TruncatedSVD
from threadpoolctl import threadpool_limits
from sklearn.ensemble import HistGradientBoostingClassifier

root=Path('../public')
runs=Path('../runs')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
csv.field_size_limit(4000000)
names=['train','id_test','ood_test']
manifest=json.loads(Path('routing_lab/public.json').read_text())
def load():
    seen=set()
    sets=[]
    for filename in names:
        p=root/(filename+'.csv')
        assert sha(p)==manifest[filename]
        with p.open(encoding='utf-8-sig',newline='') as f:
            table=csv.DictReader(f)
            keys=[k for k in table.fieldnames if k.endswith('_score')]
            assert len(keys)==5
            group=[]
            for i,row in enumerate(table):
                x=' '.join(row['query'].lower().split())
                uid=hashlib.sha256(x.encode()).hexdigest()
                if uid in seen:continue
                seen.add(uid)
                y=[float(row[k]) for k in keys]
                assert np.isfinite(y).all()
                group.append((x,uid,row['dataset_name'],y))
            sets.append(group)
    return keys,sets

def stats(p,y):
    bins=[]
    for a in np.arange(10)/10:
        mask=(p>=a)&(p<a+.1+1e-10) if a==.9 else (p>=a)&(p<a+.1)
        if mask.any():bins.append([int(mask.sum()),float(p[mask].mean()),float(y[mask].mean())])
    return dict(brier=float(np.mean((p-y)**2)),ece=sum(n*abs(a-b) for n,a,b in bins)/len(p),bins=bins)

def main():
    keys,sets=load()
    n=len(sets[0])
    split=np.array([int(r[1][:6],16)%10 for r in sets[0]])
    train=np.flatnonzero(split<7)
    val=np.flatnonzero(split==7)
    cal=np.flatnonzero(split>=8)
    data=sum(sets,[])
    sizes=list(map(len,sets))
    y=(np.array([d[3] for d in data])>=.7).astype(int)
    x=[r[0] for r in data]
    # Fit vocabulary solely on training queries. Include the tail of long instructions.
    vec=TfidfVectorizer(max_features=12000,min_df=3,sublinear_tf=True,ngram_range=(1,2))
    vec.fit([x[i] for i in train])
    X=vec.transform(x)
    svd=TruncatedSVD(64,random_state=77).fit(X[train])
    z=svd.transform(X)
    base=y[train].mean(0)
    probs={'constant':np.tile(base,(len(y),1))}
    for label,features,clf in [
        ('tfidf',X,lambda:LogisticRegression(C=4,max_iter=400)),
        ('latent',z,lambda:LogisticRegression(C=4,max_iter=400)),
        ('boost',z,lambda:HistGradientBoostingClassifier(max_iter=50,max_leaf_nodes=10,random_state=77))]:
        probs[label]=np.stack([clf().fit(features[train],t).predict_proba(features)[:,1] for t in y[train].T],axis=1)
    nn=NearestNeighbors(n_neighbors=35,metric='cosine').fit(z[train])
    probs['retrieval']=y[train][nn.kneighbors(z,return_distance=False)].mean(1)
    metric={k:float(np.mean((p[val]-y[val])**2)) for k,p in probs.items()}
    winner=min(metric,key=metric.get)
    pred=probs[winner]
    platt=[LogisticRegression(C=10).fit(a[:,None],b) for a,b in zip(pred[cal].T,y[cal].T)]
    pred=np.stack([model.predict_proba(a[:,None])[:,1] for model,a in zip(platt,pred.T)],axis=1)
    anchor=int(base.argmax())
    report=dict(keys=keys,sizes=sizes,train=len(train),validation=len(val),calibration=len(cal),development_rates=base.tolist(),validation_brier=metric,winner=winner)
    rng=np.random.default_rng(714)
    cursor=n
    for split,size in zip(names[1:],sizes[1:]):
        ids=np.arange(cursor,cursor+size);cursor+=size
        # Near duplicate audit against all development queries, sparse cosine in chunks.
        near=np.concatenate([(X[batch]@X[:n].T).max(axis=1).toarray().ravel() for batch in np.array_split(ids,max(1,size//128))])
        ids=ids[near<.9]
        q=pred[ids]
        chosen=q.argmax(1)
        fixed=y[ids,anchor]
        policy=y[ids,chosen]
        groups=np.array([data[i][2] for i in ids])
        unique=np.unique(groups)
        d=np.array([[sum((policy-fixed)[groups==g]),sum(groups==g)] for g in unique])
        boot=d[rng.integers(len(d),size=(5000,len(d)))].sum(1)
        out=report[split]=dict(n=len(ids),families=unique.tolist(),near_excluded=int(sum(near>=.9)),anchor=keys[anchor],fixed=y[ids].mean(0).tolist(),oracle=float(y[ids].max(1).mean()),accuracy=float(policy.mean()),counts=np.bincount(chosen,minlength=5).tolist(),delta_ci=np.percentile(boot[:,0]/boot[:,1],[2.5,97.5]).tolist(),calibration=[stats(a,b) for a,b in zip(q.T,y[ids].T)],risk_curve=[])
        for cutoff in [0,.6,.7,.8,.9,.95]:
            mask=q.max(1)>=cutoff
            out['risk_curve'].append([cutoff,int(mask.sum()),int(policy[mask].sum())])
        with (runs/(split+'.jsonl')).open('w') as f:
            for i,proba in zip(ids,q):
                print(json.dumps([data[i][1],data[i][2],y[i].tolist(),proba.round(6).tolist()]),file=f)
    (runs/'public-result.json').write_text(json.dumps(report,indent=2,allow_nan=False))
if __name__=='__main__':
    with threadpool_limits(2):main()
