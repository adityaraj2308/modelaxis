"""Evidence-constrained routing. Only immutable operator-reviewed profiles participate."""
import re
import math


def describe(messages):
    text = messages[-1]["content"]
    options = re.findall(r"\b([A-Za-z]+) or ([A-Za-z]+)\b", text)
    simple = (len(messages)==1 and len(text.encode()) <= 160 and text.isascii()
              and len(options)==1 and len(set(map(str.lower,options[0])))==2
              and re.search(r"\b(classify|label|choose|tag|pick|select|one word|only)\b", text, re.I)
              and not re.search(r"\b(explain|justify|json|code|reasoning|why|prove|compare)\b",text,re.I))
    return ("binary",options[0]) if simple else ("general",())


def lower(wins,n):
    # Wilson 95% lower endpoint for observed pass frequency, not a per-answer guarantee.
    p=wins/n
    z=1.96
    return (p+z*z/(2*n)-z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)))/(1+z*z/n)


def rank(messages, registry, costs, preference="balanced"):
    task,labels=describe(messages)
    scores={}
    for name, cost in costs.items():
        rec=registry[name]
        if task not in rec["tasks"]:
            continue
        wins,n=rec["tasks"][task]
        if n<30 or not 0<=wins<=n or lower(wins,n)<0.70:
            continue
        scores[name]=(wins/n,rec["binary_ms"][0] if task=="binary" and rec.get("binary_ms") else rec["median_ms"],cost)
    if not scores:
        raise ValueError("No qualified model for this request and policy")
    best=max(x[0] for x in scores.values())
    # Only switch for efficiency within 2 observed percentage points.
    eligible=[k for k,v in scores.items() if v[0]>=best-.02]
    def objective(k):
        q,ms,cost=scores[k]
        return {"quality":(-q,cost,ms),"latency":(ms,-q,cost),
                "cost":(cost,-q,ms),"balanced":(-q,ms,cost)}[preference]+(k,)
    order=sorted(eligible,key=objective) + sorted(set(scores)-set(eligible),key=objective)
    return dict(order=order[:2],task=task,preference=preference,quality_floor=.7,
                rationale={"quality":"Highest observed pass rate","latency":"Lowest median latency within quality margin",
                "cost":"Lowest conservative cost within quality margin","balanced":"Highest observed pass rate, then median latency"}[preference],
                evidence={k:registry[k]["tasks"][task] for k in order[:2]},
                qualified=len(scores),version="guarded-1")

