"""Evaluate ranking, separately from citation integrity or legal applicability."""
import argparse,json,statistics,time
from pathlib import Path
from model_eval import ROOT,EMBED,sha
from reasoning import rank_refs
from semantic import LocalEmbedding

def score(gold,ranked):
    gold=set(gold);found=set(ranked)
    return {'hit1':int(bool(gold&set(ranked[:1]))) if gold else None,'recall3':len(gold&set(ranked[:3]))/len(gold) if gold else None,'reciprocal_rank':next((1/(i+1) for i,x in enumerate(ranked) if x in gold),0) if gold else None,'no_gold_returned':bool(ranked) if not gold else None}

def evaluate(model=None):
    path=ROOT/'benchmarks/retrieval_cases_v04.json';samples=json.loads(path.read_text());out={'mode':'hybrid_embedding' if model else 'lexical','model':model,'dataset_sha256':sha(path),'status':'completed','cases':[],'limits':'Synthetic small ranking test. Retrieval relevance does not establish applicability. No-gold cases are diagnostic; retrieval is not abstention.'}
    embed=None
    if model:
        if model not in EMBED:raise ValueError('Not an embedding model')
        try:
            embed=LocalEmbedding(model);m=embed.check();out['model_digest']=m['digest']
            if not m['digest']:raise ValueError('Missing model digest')
        except Exception as e:return {**out,'status':'blocked','error':str(e)}
    for s in samples:
        refs=[{'id':k,'version':1,'locator':'L1','quote':v,'role':'reference'} for k,v in s['passages'].items()];start=time.monotonic()
        try:
            hits=embed.retrieve(s['query'],refs,limit=3) if embed else rank_refs(s['query'],refs,limit=3)
            if embed and embed._digest!=out['model_digest']:raise ValueError('Embedding digest changed')
            ranked=[x['id'] for x in hits];out['cases'].append({'id':s['id'],'gold':s['gold'],'ranked':ranked,**score(s['gold'],ranked),'status':'ok','seconds':time.monotonic()-start})
        except Exception as e:out['cases'].append({'id':s['id'],'gold':s['gold'],'status':'error','error':str(e),'seconds':time.monotonic()-start})
    rows=out['cases'];good=[r for r in rows if r['status']=='ok'];pos=[r for r in good if r['gold']];expected_positive=sum(bool(s['gold']) for s in samples)
    out['summary']={'cases':len(rows),'completed':len(good),'errors':len(rows)-len(good),'positive_cases':expected_positive,'hit1':sum(r['hit1'] for r in pos)/expected_positive if expected_positive else None,'recall3':sum(r['recall3'] for r in pos)/expected_positive if expected_positive else None,'mrr':sum(r['reciprocal_rank'] for r in pos)/expected_positive if expected_positive else None,'no_gold_returned':sum(bool(r['no_gold_returned']) for r in good if not r['gold'])}
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model',choices=sorted(EMBED));p.add_argument('--out',type=Path);a=p.parse_args();r=evaluate(a.model);s=json.dumps(r,ensure_ascii=False,indent=2);print(s)
    if a.out:a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(s+'\n',encoding='utf-8')
    if r['status']=='blocked':raise SystemExit(2)
