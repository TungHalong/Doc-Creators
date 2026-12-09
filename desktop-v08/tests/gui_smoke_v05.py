"""Run explicitly with a GUI/display: python tests/gui_smoke_v05.py."""
import sys,tempfile,tkinter as tk,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app_v05 import AppV05
from core import confirm_row
from style_engine import propose_lessons,scoped_lessons
from docx import Document
from openpyxl import load_workbook

with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp);root=tk.Tk();root.withdraw();a=AppV05(root,path/'workspace');root.update()
    try:
        assert len(a.tabs.tabs())==6
        a.reviewer.set('synthetic reviewer');a.asof.set('2026-12-07')
        with patch('app.simpledialog.askstring',return_value='Synthetic case'):a.new_case()
        for id,role,text in [('A','incoming','Yêu cầu báo cáo kỳ hiện tại.\nĐề nghị tổng hợp kết quả.'),('B','facts','Kỳ hiện tại: tháng 12.\nĐã tiếp nhận 12 hồ sơ.')]:
            p=path/(id+'.txt');p.write_text(text,encoding='utf-8');a.ws.import_source(p,id,a.who(),approved=True,role=role)
        a.source_ids=['A','B'];a.ws.snapshot(a.case,a.source_ids,a.who());a.refresh();a.plan_rules();assert a.plan is not None
        refs=a.ws.source_refs(['A'],a.asof.get());facts=a.ws.source_refs(['B'],a.asof.get());a.rows=[]
        for i,(r,f) in enumerate(zip(refs,facts),1):
            row={'task_id':f'T{i:03}','requirement':r['quote'],'source':r,'answer':'','status':'pending','evidence':[]};a.rows.append(confirm_row(row,f['quote'],[f],a.who(),a.ws,a.asof.get()))
        for k,v in {'kind':'report','relation':'up','issuer':'CO QUAN A','recipient':'CO QUAN B','subject':'Synthetic summary','number':'01/BC-A','date':'07/12/2026','signer':'TEST','incoming_number':'01/CV-GIALAP'}.items():a.meta[k].set(v)
        a.refresh_rows();a.generate();a.load_draft_text();a.audit_text();a.show_guidance();assert 'DÀN Ý' in a.value(a.audit_output)
        with patch('app_v05.simpledialog.askstring',side_effect=['scope','results']):a.map_rows()
        assert a.structure_proposal and len(a.structure_proposal['mapping'])==2
        with patch('app_v05.messagebox.askyesno',return_value=True):a.use_structure()
        assert a.draft['style_review']['profile']=='report_periodic';a.export();files=list((a.ws.root/'cases'/a.case/'05-exports').glob('*/draft.docx'));assert len(files)==1
        d=Document(files[0]);assert any('Đã tiếp nhận 12 hồ sơ.' in p.text for p in d.paragraphs)
        w=load_workbook(files[0].with_name('matrix.xlsx'),read_only=True);assert w.active.max_row==3;w.close()
        # Read approved example through file dialogs; save rule only, then revoke via GUI.
        before=path/'before.txt';after=path/'after.txt';before.write_text('Đạt được những kết quả nhất định.',encoding='utf-8');after.write_text('Đã tiếp nhận 12 hồ sơ.',encoding='utf-8')
        with patch('app_v05.filedialog.askopenfilename',side_effect=[str(before),str(after)]),patch('app_v05.messagebox.askyesno',return_value=True):a.style_pair_v05()
        with patch('app_v05.simpledialog.askstring',return_value='VAGUE_RESULT'),patch('app_v05.messagebox.askyesno',return_value=True):a.learn_scoped()
        lessons=scoped_lessons(a.ws,'report','up','report_periodic');assert len(lessons)==1
        with patch('app_v05.simpledialog.askstring',return_value=lessons[0]['id']),patch('app_v05.messagebox.askyesno',return_value=True):a.revoke_scoped()
        assert not scoped_lessons(a.ws,'report','up','report_periodic');root.update()
        print(json.dumps({'status':'passed','tabs':6,'workflow':'startup, case, source, matrix, style audit, section mapping, review, DOCX/XLSX export, learning, revoke','data':'synthetic','dialog_inputs':'mocked; widgets and files real'},ensure_ascii=False))
    finally:a.close()
