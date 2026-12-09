"""Deterministic diagnostic benchmark and local writing-review generator."""
import argparse,json,time,uuid
from pathlib import Path
from model_eval import EvalCaseAI,CHAT,preflight,sha
from style_engine import audit,profile_for,RELATIONS
ROOT=Path(__file__).resolve().parent

def lint_benchmark(path=None):
    path=path or ROOT/'benchmarks/style_cases_v05.json';suite=json.loads(Path(path).read_text(encoding='utf-8'));results=[]
    for c in suite['cases']:
        got={x['rule'] for x in audit(c['text'],c['kind'],c['relation'])['findings']};exp=set(c['expected'])
        results.append({'id':c['id'],'expected':sorted(exp),'actual':sorted(got),'missing':sorted(exp-got),'extra':sorted(got-exp),'exact':got==exp,'tp':len(got&exp),'fp':len(got-exp),'fn':len(exp-got)})
    tp=sum(r['tp'] for r in results);fp=sum(r['fp'] for r in results);fn=sum(r['fn'] for r in results)
    return {'scope':'editorial heuristic development benchmark, not independent assessment','dataset_sha256':sha(path),'cases':len(results),'exact':sum(r['exact'] for r in results),'tp':tp,'fp':fp,'fn':fn,'precision':tp/(tp+fp) if tp+fp else None,'recall':tp/(tp+fn) if tp+fn else None,'results':results}

def writing_benchmark(model,timeout=180,ai=None):
    path=ROOT/'benchmarks/writing_cases_v05.json';suite=json.loads(path.read_text(encoding='utf-8'));out={'model':model,'dataset_sha256':sha(path),'status':'completed','human_review':'not_performed','cases':[]}
    try:
        ai=ai or EvalCaseAI(model,timeout=timeout);ai.check();out['model_digest']=ai.fingerprint
    except Exception as e:return {**out,'status':'blocked','error':str(e)}
    for c in suite['cases']:
        draft={'meta':{'kind':c['kind'],'relation':c['relation']},'matrix':[{'task_id':f'T{i+1:03}','answer':x,'status':'confirmed'} for i,x in enumerate(c['facts'])]}
        profile=profile_for(c['profile'],c['kind']);rules=[{'rule':RELATIONS[c['relation']]['guidance']},{'rule':'Dàn ý tham khảo: '+'; '.join(x['title'] for x in profile['sections'])+'. Không tự bổ sung dữ liệu.'}];start=time.monotonic()
        try:
            p=ai.compose(draft,rules);text='\n'.join(x['text'] for x in p['paragraphs']);out['cases'].append({'id':c['id'],'status':'guard_passed','paragraphs':p['paragraphs'],'editorial_flags':audit(text,c['kind'],c['relation'])['findings'],'seconds':time.monotonic()-start,'human_score':None})
        except Exception as e:out['cases'].append({'id':c['id'],'status':'guard_failed','error':str(e),'seconds':time.monotonic()-start,'human_score':None})
    try:ai.check()
    except Exception as e:out['status']='invalidated';out['error']=str(e)
    return out

def blind_packet(result):
    if result['status']!='completed':raise ValueError('Only completed runs can be reviewed')
    cases={x['id']:x for x in json.loads((ROOT/'benchmarks/writing_cases_v05.json').read_text(encoding='utf-8'))['cases']};rubric={'factual_fidelity':30,'coverage':25,'scope_and_citations':20,'administrative_vietnamese':15,'structure':10};rid=uuid.uuid4().hex[:12]
    return {'review_id':rid,'rubric':rubric,'critical_failures':['invented facts/numbers/references','unauthorized decision','omitted required information'],'items':[{'id':r['id'],'kind':cases[r['id']]['kind'],'relation':cases[r['id']]['relation'],'facts':cases[r['id']]['facts'],'required':cases[r['id']]['required'],'paragraphs':r.get('paragraphs',[]),'guard_status':r['status'],'scores':{k:None for k in rubric},'critical_failure':None,'notes':''} for r in result['cases']]},{'review_id':rid,'model':result['model'],'digest':result['model_digest']}

def write(path,x):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model',choices=sorted(CHAT));p.add_argument('--out',required=True,type=Path);p.add_argument('--blind-dir',type=Path);p.add_argument('--timeout',default=180,type=int);a=p.parse_args();r=writing_benchmark(a.model,a.timeout) if a.model else lint_benchmark();write(a.out,r);print(json.dumps({k:v for k,v in r.items() if k not in ('results','cases')},ensure_ascii=False,indent=2))
    if a.model and a.blind_dir and r['status']=='completed':
        b,key=blind_packet(r);write(a.blind_dir/('review-'+b['review_id']+'.json'),b);write(a.blind_dir/('key-'+b['review_id']+'.json'),key)
    if r.get('status') in ('blocked','invalidated'):raise SystemExit(2)
