"""Real Tk widgets and files, synthetic data; modal confirmation mocked."""
import sys,tempfile,tkinter as tk,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app_v08 import AppV08
from demo_v08 import demo
from suite_v08 import verify_bundle

with tempfile.TemporaryDirectory() as t:
    p=Path(t);root=tk.Tk();root.withdraw();app=AppV08(root,p/'ws');root.update()
    try:
        assert len(app.tabs.tabs())==11
        d=demo(app.ws,p/'templates');app.reviewer.set('Synthetic reviewer');app.asof.set('2026-12-09');app.case=d['case'];app.rows=d['rows'];app.source_ids=[x['id'] for x in app.ws.get('case',app.case)['sources']]
        app.rag_query.set('báo cáo khảo sát');app.find_rag();assert json.loads(app.value(app.rag_results))
        app.bundle_id.set(d['graph_id']);app.bundle_open();app.bundle_view();app.bundle_suggest();app.show(app.bundle_values,d['entries']);app.bundle_check();assert json.loads(app.value(app.bundle_results))['status']=='DRAFT_ONLY'
        with patch('app_v08.messagebox.askyesno',return_value=True):app.bundle_export()
        out=Path(json.loads(app.value(app.bundle_results))['path']);assert verify_bundle(out) and len(list(out.rglob('draft.*')))==7
        app.audit();assert json.loads(app.value(app.sec_results))['ok'];root.update()
        print(json.dumps({'status':'passed','tabs':11,'workflow':'case RAG, linked graph open/view, candidate selection, dossier preview/export, hash verification and DB audit','real_files':7,'dialogs':'mocked','platform':sys.platform,'data':'synthetic'},ensure_ascii=False))
    finally:app.close()
