from .decision import describe


def instruction(messages, name):
    kind, labels = describe(messages)
    if kind == "binary" and binary_request(messages):
        from .selector import FAST
        from .tools_local import SYSTEM
        if name == FAST:
            return SYSTEM
        return f"Read the entire request. Choose the best category. Reply with exactly one word: {labels[0]} or {labels[1]}."
    return "Follow the user's requested format exactly. Be concise. Do not add a preamble or explanation unless requested."

def binary_request(messages):
    import re
    return describe(messages)[0]=="binary" and bool(re.search(
        r"\b(classify|label|choose|select|pick|tag|one word|answer only|only answer|return only|reply with only|respond with only)\b",
        messages[-1]["content"], re.I))

def choose_reviewed(messages,registry,costs,preference):
    from .decision import rank,lower
    if not binary_request(messages):
        proxy=[dict(role="user",content="general")]
        return rank(proxy,registry,costs,preference)
    result=rank(messages,registry,costs,preference)
    if preference=="latency":
        records={k:registry[k] for k in costs if "binary" in registry[k]["tasks"]}
        rates={k:r["tasks"]["binary"][0]/r["tasks"]["binary"][1] for k,r in records.items()
               if r["tasks"]["binary"][1]>=30 and lower(*r["tasks"]["binary"])>=.7}
        best=max(rates.values())
        # Only opt-in speed trades at most one additional observed miss per 30.
        valid=[k for k in rates if best-rates[k]<=1/30+1e-10]
        order=sorted(valid,key=lambda k:(records[k]["binary_ms"][0],-rates[k],k))
        result.update(order=order[:2],evidence={k:records[k]["tasks"]["binary"] for k in order[:2]},
                      rationale="Lowest classification median within one observed miss per 30 of best")
    return result
