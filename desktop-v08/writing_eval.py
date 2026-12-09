"""Generate synthetic drafts for independent blind human review, not auto-score prose."""
import argparse,json,time,uuid
from pathlib import Path
from model_eval import EvalCaseAI, CHAT, ROOT, sha

def evaluate(model,timeout=180,ai=None):
    path=ROOT/'benchmarks/writing_review_v04.json';suite=json.loads(path.read_text());out={'status':'completed','model':model,'dataset_sha256':sha(path),'cases':[],'human_review':'not_performed','limits':'Automatic checks verify JSON, cited task IDs, number literals; reviewers must judge truth, completeness, tone, scope and citations.'}
    try:
        ai=ai or EvalCaseAI(model,timeout=timeout);ai.check();out['model_digest']=ai.fingerprint
    except Exception as e:return {**out,'status':'blocked','error':str(e)}
    for case in suite['cases']:
        started=time.monotonic()
        # The facts are synthetic and already marked confirmed for this isolated test.
        # The gold requirements/rubric are deliberately not supplied to the model.
        draft={'meta':{'kind':case['kind']},'matrix':[{'task_id':f'T{i+1:03}','answer':f,'status':'confirmed'} for i,f in enumerate(case['facts'])]}
        try:
            p=ai.compose(draft);out['cases'].append({'id':case['id'],'status':'automatic_guard_passed','paragraphs':p['paragraphs'],'seconds':time.monotonic()-started,'manual_score':None})
        except Exception as e:out['cases'].append({'id':case['id'],'status':'automatic_guard_failed','error':f'{type(e).__name__}: {e}','seconds':time.monotonic()-started,'manual_score':None})
    try:ai.check()
    except Exception as e:out['status']='invalidated';out['error']=str(e)
    out['summary']={'cases':len(out['cases']),'automatic_guard_passed':sum(r['status']=='automatic_guard_passed' for r in out['cases']),'automatic_guard_failed':sum(r['status']=='automatic_guard_failed' for r in out['cases']),'human_scored':0}
    return out

def blind_packet(result):
    if result.get('status')!='completed':raise ValueError('Only completed runs can be reviewed')
    data=json.loads((ROOT/'benchmarks/writing_review_v04.json').read_text());cases={x['id']:x for x in data['cases']};rid=uuid.uuid4().hex[:12]
    return {'review_id':rid,'rubric':data['rubric'],'critical_failures':data['critical_failures'],'items':[{'id':r['id'],'facts':cases[r['id']]['facts'],'required':cases[r['id']]['required'],'paragraphs':r.get('paragraphs',[]),'automatic_guard_status':r['status'],'scores':{k:None for k in data['rubric']},'critical_failure':None,'reviewer_notes':''} for r in result['cases']]},{'review_id':rid,'model':result['model'],'model_digest':result['model_digest']}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model',choices=sorted(CHAT),required=True);p.add_argument('--timeout',type=int,default=180);p.add_argument('--out',type=Path,required=True);p.add_argument('--blind-dir',type=Path);a=p.parse_args();r=evaluate(a.model,a.timeout);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k!='cases'},ensure_ascii=False,indent=2))
    if a.blind_dir and r['status']=='completed':
        blind,answer=blind_packet(r);a.blind_dir.mkdir(parents=True,exist_ok=True);(a.blind_dir/('review-'+blind['review_id']+'.json')).write_text(json.dumps(blind,ensure_ascii=False,indent=2),encoding='utf-8');(a.blind_dir/('key-'+blind['review_id']+'.json')).write_text(json.dumps(answer,ensure_ascii=False,indent=2),encoding='utf-8')
    if r['status'] in ('blocked','invalidated'):raise SystemExit(2)
