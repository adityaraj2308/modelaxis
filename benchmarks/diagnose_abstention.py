"""Audit the previous observations without changing their labels or thresholds."""
import json,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app.intelligence import train,split_rows,predict,describe
source=Path(sys.argv[1]);rows=[json.loads(x) for x in source.read_text().splitlines()]
payload,meta=train(rows);parts=split_rows(rows);report={'split':meta['split'],'models':{},'oracle':{},'category_mismatch':[]}
for model,artifact in payload['models'].items():
    subset=[r for r in parts['test'] if r['model']==model]
    pred=[next(x for x in predict(payload,r['prompt']) if x['model']==model) for r in subset]
    report['models'][model]={'quality_margin':artifact['quality_margin'],'alpha':artifact['alpha'],'training_mean':float(np.mean([r['quality'] for r in parts['train'] if r['model']==model])),'validation_mean':float(np.mean([r['quality'] for r in parts['validation'] if r['model']==model])),'test_mean':float(np.mean([r['quality'] for r in subset])),'test_mae':float(np.mean([abs(p['quality']-r['quality']) for p,r in zip(pred,subset)])),'prediction_range':[min(p['quality'] for p in pred),max(p['quality'] for p in pred)],'lower_bound_range':[min(p['quality_lower'] for p in pred),max(p['quality_lower'] for p in pred)]}
for floor in [.5,.7,.9]:
    best=[max(r['quality'] for r in parts['test'] if r['prompt']==p) for p in {r['prompt'] for r in parts['test']}]
    report['oracle'][str(floor)]={'test_prompts':len(best),'feasible_prompts':sum(q>=floor for q in best),'feasible_coverage':sum(q>=floor for q in best)/len(best)}
report['category_distribution']={part:{c:sum(r.get('category')==c for r in records)//len(payload['models']) for c in sorted({r.get('category','general') for r in rows})} for part,records in parts.items()}
print(json.dumps(report,indent=2))
