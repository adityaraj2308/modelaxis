"""Post-test diagnosis only. Never used to choose hyperparameters."""
from common import A, B, L, OUT, read
from collections import Counter
import json

rows = read(OUT / 'decisions.json')
report = {}
for name in (A, L, 'smart', 'semantic', 'agreement'):
    counts = Counter()
    for row in rows:
        selected, anchor = row[name], row[B]
        if not selected['answered']:
            kind = 'abstain'
        elif selected['chosen'] == B:
            kind = 'anchor'
        else:
            kind = 'switch'
        counts[f"{kind}_anchor{anchor['passed']}_policy{selected['passed']}"] += 1
    report[name] = dict(sorted(counts.items()))
print(json.dumps(report, indent=2))
