"""Real Tk widgets, files and stale-source check; confirmation dialogs mocked."""
import sys,tempfile,tkinter as tk,json
from pathlib import Path
from unittest.mock import patch
from docx import Document
from openpyxl import Workbook,load_workbook
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app_v09 import AppV09
from register_v09 import get_register,register_rows,period_report
from skill_factory import stage,activate
from suite_v08 import propose_graph,save_graph,bundle_candidates,verify_bundle
D='2026-12-09';WHO='Synthetic reviewer'
with tempfile.TemporaryDirectory() as t:
    p=Path(t);root=tk.Tk();root.withdraw();app=AppV09(root,p/'ws');root.update()
    try:
        assert len(app.tabs.tabs())==12
        app.reviewer.set(WHO);app.asof.set(D);app.register_scope.set('DEMO');app.register_start.set('2026-12-01');app.register_end.set(D);app.case,_=app.ws.create_case('Synthetic linked report',WHO)
        with patch('app_v09.messagebox.askyesno',return_value=True):
            app.reg_example();app.reg_save();app.reg_new();app.show(app.reg_row,{'record_id':'R1','scope':'DEMO','event_date':D,'values':{'subject':'Synthetic','received':10,'resolved':8,'state':'done'},'reason':'Reviewed demo'});app.reg_write();app.reg_report();assert app.report['metrics']['Total received']=='10'
            # Learn a report template, link summary into the same bundle candidate flow.
            f=p/'report.docx';d=Document();d.add_heading('SYNTHETIC REPORT',0);d.add_paragraph('Total received:');d.save(f);s=stage(app.ws,'REPORT',f,WHO,permitted=True);field=app.ws.get('skill','REPORT')['profile']['fields'][0];activate(app.ws,'REPORT',s['version'],WHO,'report',overrides={field['id']:{'type':'integer','nonnegative':True}},approved=True,clean_template=True);g=propose_graph(app.ws,['REPORT']);key=next(iter(g['shared']));save_graph(app.ws,'REPORT',g,[{'values':{key:10},'expected':{key:'10'}}],WHO,approved=True)
            app.reg_publish();app.bundle_id.set('REPORT');app.bundle_open();app.bundle_suggest();m=app.candidate_cache['fields'][key]['matches'][0];app.show(app.bundle_values,{key:{'value':m['value'],'evidence':m['evidence'],'reason':'Reviewed register source'}});app.bundle_check()
            with patch('app_v08.messagebox.askyesno',return_value=True):app.bundle_export()
            out=Path(json.loads(app.value(app.bundle_results))['path']);assert verify_bundle(out);assert any('Total received: 10' in x.text for x in Document(next(out.rglob('draft.docx'))).paragraphs)
            with patch('app_v09.filedialog.asksaveasfilename',return_value=str(p/'register.xlsx')):app.reg_export()
            w=load_workbook(p/'register.xlsx');assert w['Register']['G2'].value==10;w.close()
            app.reg_new();app.show(app.reg_row,{'record_id':'R2','scope':'DEMO','event_date':D,'values':{'subject':'Synthetic','received':5,'resolved':2,'state':'pending'},'reason':'Reviewed new row'});app.reg_write();assert app.ws.regenerate_check(app.case)
            try:app.bundle_check();raise AssertionError('Stale source accepted')
            except ValueError:pass
            app.reg_report();app.reg_publish();assert not app.ws.regenerate_check(app.case);assert app.report['metrics']['Total received']=='15';app.bundle_suggest();assert app.candidate_cache['fields'][key]['matches'][0]['value']=='15'
        root.update();print(json.dumps({'status':'passed','tabs':12,'workflow':'register creation, reviewed rows, period calculation, XLSX export, source publication, graph candidate selection, real DOCX export, late-row invalidation and republishing','dialogs':'mocked','platform':sys.platform,'data':'synthetic'},ensure_ascii=False))
    finally:app.close()
