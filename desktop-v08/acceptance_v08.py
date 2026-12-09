"""Reproducible synthetic acceptance probes; no real model quality claims."""
import argparse,json,platform,statistics,sys,tempfile,time
from pathlib import Path
from core import LocalAI
from secure_v08 import LocalWorkspace,audit_workspace,encrypt_backup,restore_backup
from suite_v08 import rag_search,verify_bundle
from retrieval_eval import score
from demo_v08 import demo

ROOT=Path(__file__).resolve().parent
WHO='Synthetic reviewer';DATE='2026-12-09'
def add(w,p,id,text,role='reference'):
    p.write_text(text,encoding='utf-8');w.import_source(p,id,WHO,role=role,approved=True)
def benchmark_retrieval(root):
    samples=json.loads((ROOT/'benchmarks/retrieval_cases_v04.json').read_text(encoding='utf-8'));rows=[]
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        p=Path(tmp);w=LocalWorkspace(p/'ws')
        try:
            for s in samples:
                c,_=w.create_case(s['id'],WHO);ids=[]
                for id,text in s['passages'].items():
                    n=s['id']+'_'+id;ids.append(n);add(w,p/'source.txt',n,text)
                w.snapshot(c,ids,WHO);rank=[r['id'].split('_',1)[1] for r in rag_search(w,c,DATE,s['query'],3)];rows.append({'id':s['id'],'ranked':rank,'gold':s['gold'],**score(s['gold'],rank)})
        finally:w.close()
    pos=[r for r in rows if r['gold']];return {'cases':rows,'summary':{'hit1':sum(r['hit1'] for r in pos)/len(pos),'recall3':sum(r['recall3'] for r in pos)/len(pos),'mrr':sum(r['reciprocal_rank'] for r in pos)/len(pos),'positive_cases':len(pos),'no_gold_returned':sum(bool(r['no_gold_returned']) for r in rows if not r['gold'])},'scope':'Development synthetic cases, lexical BM25, no independent adjudication.'}
def performance(root):
    result=[]
    for size in (1000,5000,10000):
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            p=Path(tmp);w=LocalWorkspace(p/'ws')
            try:
                case,_=w.create_case('Synthetic performance',WHO);ids=[]
                for start in range(0,size,500):
                    n='S'+str(start);ids.append(n);add(w,p/'source.txt',n,'\n'.join(f'Hồ sơ hành chính giả lập số {i}: thống kê khảo sát nhóm {i%30}.' for i in range(start,min(size,start+500))))
                w.snapshot(case,ids,WHO);elapsed=[]
                for _ in range(5):
                    t=time.perf_counter();hits=rag_search(w,case,DATE,'thống kê khảo sát nhóm 12',10);elapsed.append(time.perf_counter()-t);assert len(hits)==10
                result.append({'passages':size,'queries':5,'median_ms':round(statistics.median(elapsed)*1000,2),'max_ms':round(max(elapsed)*1000,2),'includes_source_hash_verification':True})
            finally:w.close()
    return result

def models():
    out={}
    for m in ('qwen3.5:2b','qwen3.5:4b','qwen3.5:9b','qwen3-embedding:0.6b'):
        try:
            r=LocalAI(m,timeout=3).check();out[m]={'status':'available_not_benchmarked','digest':r.get('digest')}
        except Exception as e:out[m]={'status':'blocked','error':str(e)}
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args()
    with tempfile.TemporaryDirectory() as t:
        root=Path(t);w=LocalWorkspace(root/'ws');start=time.perf_counter()
        try:
            d=demo(w,root/'templates');path=Path(d['bundle']);assert verify_bundle(path);out={'synthetic_bundle':{k:d[k] for k in ('nodes','shared_fields','bindings','rules','file_count','verified')},'bundle_demo_ms':round((time.perf_counter()-start)*1000,2),'audit':audit_workspace(w)}
            out['layout_checks']={x.parent.name:json.loads(x.read_text())['same_supported_layout'] for x in path.rglob('layout-check.json')};bk=root/'backup.dcbackup';encrypt_backup(w,bk,'Synthetic-only-acceptance-passphrase');restore_backup(bk,root/'restored','Synthetic-only-acceptance-passphrase');restored=LocalWorkspace(root/'restored');out['backup_restore']=audit_workspace(restored)['ok'] and (restored.root/'cases'/d['case']/'05-exports').is_dir();restored.close()
        finally:w.close()
        out.update(environment={'platform':platform.platform(),'python':sys.version.split()[0]},retrieval=benchmark_retrieval(root),performance=performance(root),models=models(),limitations=['No real LLM inference or semantic quality score','No macOS ARM64 build or test','No specialist-format validation or security accreditation','Only synthetic data'])
    dest=Path(a.out)
    if dest.exists():raise ValueError('Output already exists')
    dest.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
