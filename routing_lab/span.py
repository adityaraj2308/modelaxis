"""Evidence-grounded extractive QA; separate task and grading protocol."""
from common import *
import re,string,collections,random,httpx
file=Path('../public/squad.json')
SHA='95aa6a52d5d6a735563366753ca50492a658031da74f301ac5238b03966972c9'
def questions():
    if not file.exists():
        r=httpx.get('https://rajpurkar.github.io/SQuAD-explorer/dataset/dev-v1.1.json',timeout=90,follow_redirects=True)
        r.raise_for_status()
        file.parent.mkdir(exist_ok=True)
        file.write_bytes(r.content)
    assert digest(file)==SHA
    rng=random.Random(271)
    topics=read(file)['data']
    rng.shuffle(topics)
    out=[]
    for topic in topics:
        paragraphs=topic['paragraphs']
        rng.shuffle(paragraphs)
        n=0
        for p in paragraphs:
            if not 100<=len(p['context'].encode())<=1150:continue
            q=rng.choice(p['qas'])
            if len(q['question'].encode())>200:continue
            out.append(dict(topic=topic['title'],context=p['context'],id=q['id'],question=q['question'],gold=[a['text'] for a in q['answers']]))
            n+=1
            if n==2:break
    return out
def normalize(s):
    s=''.join(c for c in s.lower() if c not in string.punctuation)
    return re.sub(r'\b(a|an|the)\b',' ',s).split()
def f1(s,t):
    a,b=normalize(s),normalize(t)
    n=sum((collections.Counter(a)&collections.Counter(b)).values())
    return 2*n/(len(a)+len(b)) if n else float(a==b)
def grade_span(q,a):
    return max(f1(a,t) for t in q['gold'])
def messages(q):
    return [dict(role='system',content='Answer the question by copying the shortest exact answer span from the passage. Return just the span, no quotes or punctuation added.'),
            dict(role='user',content='Passage: '+q['context']+'\nQuestion: '+q['question'])]
def collect_span(split):
    qs=questions()
    assert len(qs)==96
    if split=='test':
        for p,h in read(OUT/'span-lock.json').items():assert digest(p)==h
    path=OUT/('span-'+split+'.jsonl')
    seen={(r['id'],r['model']) for r in rows(path)}
    clients={}
    with path.open('a') as f:
        for i,q in enumerate(qs[:24] if split=='dev' else qs[24::2]):
            for m in ([A,B] if i%2 else [B,A]):
                if (q['id'],m) in seen:continue
                if m not in clients:clients[m]=session()
                while True:
                    t=time.perf_counter()
                    r=clients[m].post('/v1/chat/completions',json=dict(model=m,messages=messages(q),temperature=0,max_tokens=48))
                    ms=(time.perf_counter()-t)*1000
                    if r.status_code!=429:break
                    time.sleep(61)
                r.raise_for_status()
                d=r.json()
                assert d['model']==m
                print(json.dumps(dict(id=q['id'],model=m,ms=ms,tokens=d['usage']['total_tokens'],answer=d['choices'][0]['message']['content'])),file=f,flush=True)
if __name__=='__main__':collect_span(sys.argv[1])
