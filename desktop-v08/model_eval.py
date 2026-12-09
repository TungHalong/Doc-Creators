"""Reproducible synthetic evaluation harness; no remote APIs or auto-downloads."""
from __future__ import annotations
import argparse, hashlib, json, platform, shutil, statistics, tempfile, time, urllib.error
from pathlib import Path
from core import Workspace, LocalAI, digest
from reasoning import CaseAI, prepare, propose_case, candidates, key, rank_refs
from semantic import LocalEmbedding

ROOT=Path(__file__).resolve().parent
DATE='2026-12-07'
CASEFILE=ROOT/'benchmarks/cases_v04.json'
CATALOG=json.loads((ROOT/'benchmarks/models_v04.json').read_text())
CHAT={m['tag'] for m in CATALOG['candidates'] if m['kind']=='chat'}
EMBED={m['tag'] for m in CATALOG['candidates'] if m['kind']=='embedding'}

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def preflight():
    info={'platform':platform.platform(),'machine':platform.machine(),'python':platform.python_version(),'ollama_executable':shutil.which('ollama'),'api':'http://127.0.0.1:11434','server_reachable':False,'installed':[],'cloud_disabled_verified':False}
    ai=LocalAI(timeout=3)
    try:
        info['server_version']=ai._http('/api/version').get('version');info['server_reachable']=True
        info['installed']=[{k:m.get(k) for k in ('name','model','digest','size','remote_model','remote_host')} for m in ai._http('/api/tags').get('models',[])]
    except Exception as e:info['error']=f'{type(e).__name__}: {e}'
    return info

class EvalCaseAI(CaseAI):
    """Evaluation adapter: require installed digest; collect response metrics without storing hidden reasoning."""
    def __init__(self,model,num_ctx=8192,timeout=180,transport=None):
        if model not in CHAT:raise ValueError('Model is not a registered local chat candidate')
        if num_ctx not in (4096,8192,16384):raise ValueError('Unsupported test context')
        super().__init__(model,timeout,transport,num_ctx)
        self._raw=self.transport;self.transport=self._observe;self.metrics=[];self.fingerprint=None
    def _observe(self,path,body=None):
        if path not in ('/api/tags','/api/show','/api/chat'):raise ValueError('Unexpected endpoint')
        if path=='/api/chat':
            # Do not pass external tools or URLs to the model runtime.
            body={**body,'keep_alive':0,'options':{**body.get('options',{}),'seed':42}}
        started=time.monotonic();r=self._raw(path,body)
        if path=='/api/chat':
            self.metrics.append({'seconds':time.monotonic()-started,**{k:r.get(k) for k in ('total_duration','load_duration','prompt_eval_count','prompt_eval_duration','eval_count','eval_duration','done_reason')}})
            if r.get('done') is False or r.get('done_reason')=='length':raise ValueError('Incomplete model output')
            if r.get('model') and r['model']!=self.model:raise ValueError('Unexpected response model')
        return r
    def check(self):
        m=super().check();fingerprint=m.get('digest')
        if not fingerprint:raise ValueError('Missing model digest')
        if self.fingerprint and fingerprint!=self.fingerprint:raise ValueError('Model digest changed mid-run')
        self.fingerprint=fingerprint;return m

def score_case(sample,rows):
    expected={tuple(x) for x in sample['expected']}
    actual={(r['source']['id'],r['source']['locator'],k) for r in rows for k in r['product_kinds']}
    scopes={tuple(x) for x in sample.get('scope_labels',[])}
    got_scopes={(r['source']['id'],r['source']['locator'],r['scope']) for r in rows}
    scope_hits=sum((x in got_scopes and not any(y[:2]==x[:2] and y!=x for y in got_scopes)) for x in scopes)
    return {'expected':sorted(expected),'actual':sorted(actual),'tp':len(expected&actual),'fp':len(actual-expected),'fn':len(expected-actual),'exact':actual==expected,'scope_correct':scope_hits,'scope_total':len(scopes),'missing':sorted(expected-actual),'unexpected':sorted(actual-expected)}

def summary(rows):
    good=[r for r in rows if r['status']=='ok'];tp=sum(r['tp'] for r in good);fp=sum(r['fp'] for r in good);fn=sum(r['fn'] for r in good)+sum(len(r['expected']) for r in rows if r['status']!='ok');errors=len(rows)-len(good)
    p=tp/(tp+fp) if tp+fp else None;r=tp/(tp+fn) if tp+fn else None
    f1=(2*p*r/(p+r) if p+r else 0.0) if p is not None and r is not None else None
    scopes=sum(x.get('scope_total',0) for x in rows);seconds=[x['seconds'] for x in rows]
    return {'cases':len(rows),'completed':len(good),'errors':errors,'exact_matches':sum(x['exact'] for x in good),'tp':tp,'fp':fp,'fn_including_errors':fn,'precision':p,'recall':r,'f1':f1,'scope_correct':sum(x['scope_correct'] for x in good),'scope_total':scopes,'median_seconds':statistics.median(seconds) if seconds else None,'review_gate': 'not_eligible' if errors or p is None or r is None or p<.95 or r<.90 or sum(x['scope_correct'] for x in good)!=scopes or any(x['fp'] for x in good if x['group'] in ('negative','injection','conditional')) else 'eligible_for_human_review_only'}

def evaluate_case(sample,ai=None):
    start=time.monotonic();result=[];ctx=None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp);ws=Workspace(path/'ws')
            try:
                cid,_=ws.create_case(sample['id'],'synthetic tester');ids=[]
                def add(sid,lines,role):
                    f=path/(sid+'.txt');f.write_text('\n'.join(lines),encoding='utf-8');ws.import_source(f,sid,'synthetic tester',approved=True,role=role)
                    if role!='reference':ids.append(sid)
                add('A',sample['incoming'],'incoming')
                for sid,lines in sample.get('incoming_extra',{}).items():add(sid,lines,'incoming')
                for sid,lines in sample.get('references',{}).items():add(sid,lines,'reference')
                for sid,lines in sample.get('facts',{}).items():add(sid,lines,'facts')
                ws.snapshot(cid,ids,'synthetic tester');ctx=prepare(ws,cid,DATE)
                if ai:
                    # Same single inference for model-only and hybrid; no gold labels in prompt.
                    rows=ai.propose(ctx['incoming'],ctx['related'],ctx['lessons'],ctx['workflows'])
                    class Replayed:
                        def propose(self,*a):return rows
                    sources={'model_only':rows,'hybrid':propose_case(ctx,Replayed())['tasks']}
                else:sources={'rules_only':propose_case(ctx)['tasks']}
                for mode,rows in sources.items():
                    verified=all(ws.verify(r['source'],DATE) and all(ws.verify(x,DATE) for x in r.get('related',[])) for r in rows)
                    if not verified:raise ValueError('Evidence integrity failure')
                    result.append({'mode':mode,'status':'ok','id':sample['id'],'group':sample['group'],**score_case(sample,rows),'quotes_verified':True,'seconds':round(time.monotonic()-start,5)})
            finally:ws.close()
    except Exception as e:
        return [{'mode':mode,'id':sample['id'],'group':sample['group'],'status':'error','error':f'{type(e).__name__}: {e}','expected':sample['expected'],'scope_total':len(sample.get('scope_labels',[])),'seconds':round(time.monotonic()-start,5)} for mode in (('model_only','hybrid') if ai else ('rules_only',))]
    return result

def evaluate(model=None,repeat=1,num_ctx=8192,timeout=180):
    if not 1<=repeat<=5:raise ValueError('Repeat must be 1–5')
    samples=json.loads(CASEFILE.read_text());info=preflight();out={'schema':'v04','dataset_sha256':sha(CASEFILE),'environment':info,'model':model,'repeat':repeat,'num_ctx':num_ctx if model else None,'code_hashes':{f:sha(ROOT/f) for f in ('model_eval.py','reasoning.py','core.py')},'status':'completed','runs':[],'limits':'Synthetic development set; no independent expert adjudication. Type and explicit scope labels only. Quote integrity is not semantic correctness. No production approval.'}
    ai=None
    if model:
        try:
            ai=EvalCaseAI(model,num_ctx,timeout);ai.check();out['model_digest']=ai.fingerprint
        except Exception as e:
            return {**out,'status':'blocked','error':f'{type(e).__name__}: {e}','runs':[]}
    for rep in range(repeat):
        rows=[]
        for sample in samples:rows.extend(evaluate_case(sample,ai))
        if ai:
            try:ai.check()
            except Exception as e:out['status']='invalidated';out['error']=str(e)
        modes=sorted({x['mode'] for x in rows});out['runs'].append({'repeat':rep+1,'summary':{m:summary([x for x in rows if x['mode']==m]) for m in modes},'groups':{m:{g:summary([x for x in rows if x['mode']==m and x['group']==g]) for g in sorted({x['group'] for x in rows})} for m in modes},'details':rows})
    if ai:out['inference_metrics']=ai.metrics
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument('--model',choices=sorted(CHAT));p.add_argument('--repeat',type=int,default=1);p.add_argument('--num-ctx',type=int,default=8192);p.add_argument('--timeout',type=int,default=180);p.add_argument('--preflight',action='store_true');p.add_argument('--out',type=Path);a=p.parse_args()
    r=preflight() if a.preflight else evaluate(a.model,a.repeat,a.num_ctx,a.timeout)
    text=json.dumps(r,ensure_ascii=False,indent=2);print(text)
    if a.out:a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(text+'\n',encoding='utf-8')
    if r.get('status') in ('blocked','invalidated'):raise SystemExit(2)
if __name__=='__main__':main()
