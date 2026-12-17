from common import *

def panel(split):
    for line in (D/(split+'.txt')).read_text(encoding='utf-8-sig').splitlines():
        prompt,target=line.split('|')
        yield dict(messages=[dict(role='assistant' if j%2 else 'user',content=s) for j,s in enumerate(prompt.split('~'))],target=target)

def passed(q,r):
    return int(r['answer'].strip().casefold() in q['target'].casefold().split(';'))

if __name__=='__main__':
    split=sys.argv[1]
    if split=='unseen':
        for f,h in read(OUT/'decision-lock.json').items():
            if digest(f)!=h: raise ValueError(f)
    collect(list(panel(split)),[A,B],OUT/(split+'.jsonl'))
