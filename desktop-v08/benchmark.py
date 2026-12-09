"""Small synthetic administrative reasoning benchmark. No model download; no cloud."""
import argparse, json, tempfile, time
from pathlib import Path
from core import Workspace
from reasoning import CaseAI, prepare, propose_case

def run(model=None):
    cases=json.loads((Path(__file__).parent/'benchmarks/cases.json').read_text(encoding='utf-8'));out=[];total_tp=total_fp=total_fn=0
    ai=CaseAI(model) if model else None
    metadata=ai.check() if ai else None
    for sample in cases:
        start=time.monotonic()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);ws=Workspace(p/'ws')
            try:
                cid,_=ws.create_case(sample['id'],'synthetic evaluator');f=p/'incoming.txt';f.write_text('\n'.join(sample['incoming']),encoding='utf-8');ws.import_source(f,'A','synthetic evaluator',approved=True,role='incoming');ws.snapshot(cid,['A'],'synthetic evaluator');plan=propose_case(prepare(ws,cid,'2026-12-07'),ai)
                actual={(int(r['source']['locator'][1:]),k) for r in plan['tasks'] for k in r['product_kinds']};expected={tuple(x) for x in sample['expected']};tp=len(actual&expected);fp=len(actual-expected);fn=len(expected-actual);total_tp+=tp;total_fp+=fp;total_fn+=fn;out.append({'id':sample['id'],'expected':sorted(expected),'actual':sorted(actual),'exact_match':actual==expected,'unclassified':len(plan['unclassified']),'seconds':round(time.monotonic()-start,3)})
            finally:ws.close()
    precision=total_tp/max(1,total_tp+total_fp);recall=total_tp/max(1,total_tp+total_fn)
    return {'mode':'model_plus_rules' if model else 'rules_only','model':model,'model_digest':metadata.get('digest') if metadata else None,'cases':len(out),'exact_matches':sum(x['exact_match'] for x in out),'precision':precision,'recall':recall,'f1':2*precision*recall/max(1e-9,precision+recall),'details':out,'limits':'Synthetic small benchmark, checks proposed document type against line IDs only. Does not grade legal correctness, factual accuracy, scope, or Vietnamese writing quality.'}
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--model');ap.add_argument('--out',type=Path);args=ap.parse_args();r=run(args.model);s=json.dumps(r,ensure_ascii=False,indent=2);print(s)
    if args.out:args.out.write_text(s,encoding='utf-8')
