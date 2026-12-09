"""GUI integration with synthetic files; modal responses mocked only."""
import json, sys, tempfile, tkinter as tk
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app_v06 import AppV06
from docx import Document
from openpyxl import Workbook,load_workbook

with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp);root=tk.Tk();root.withdraw();a=AppV06(root,p/'ws');root.update()
    try:
        assert len(a.tabs.tabs())==7
        a.reviewer.set('Synthetic reviewer');a.asof.set('2026-12-07')
        with patch('app.simpledialog.askstring',return_value='Synthetic skill case'):a.new_case()
        d=Document();d.add_heading('KẾ HOẠCH',0);d.add_paragraph('Tên: {{name}}');d.add_paragraph('Ngày bắt đầu: ...');d.add_paragraph('Ngày kết thúc: ...');f=p/'template.docx';d.save(f)
        with patch('app_v06.filedialog.askopenfilename',return_value=str(f)),patch('app_v06.messagebox.askyesno',return_value=True):a.import_skill()
        s=a.ws.get('skill','M001');assert s['status']=='pending' and s['profile']['kind']=='plan' and len(s['profile']['constraints'])==1
        with patch('app_v06.messagebox.askyesno',return_value=True):a.approve_skill()
        s=a.ws.get('skill','M001');assert s['status']=='active'
        data=p/'facts.txt';data.write_text('name: Hoạt động giả lập\nNgày bắt đầu: 2026-12-01\nNgày kết thúc: 2026-12-07',encoding='utf-8');a.ws.import_source(data,'F','Synthetic reviewer',approved=True,role='facts');a.ws.snapshot(a.case,['F'],a.who());a.suggest_values();r=json.loads(a.value(a.skill_view));assert all(x['status']=='candidate' for x in r['rows']);
        with patch('app_v06.messagebox.askyesno',return_value=True):a.use_candidates()
        with patch('app_v06.messagebox.askyesno',return_value=True):a.export_skill()
        out=list((a.ws.root/'cases'/a.case/'05-exports').glob('*/draft.docx'));assert len(out)==1 and 'Hoạt động giả lập' in '\n'.join(x.text for x in Document(out[0]).paragraphs);assert len(json.loads((out[0].parent/'manifest.json').read_text())['source_evidence'])==3
        a.skill_id.set('M002');w=Workbook();s=w.active;s.title='Form';s.append(['BIỂU MẪU']);s.append(['A','{{count_a}}']);s.append(['B','{{count_b}}']);s.append(['Tổng','=SUM(B2:B3)']);f=p/'template.xlsx';w.save(f);w.close()
        with patch('app_v06.filedialog.askopenfilename',return_value=str(f)),patch('app_v06.messagebox.askyesno',return_value=True):a.import_skill()
        a.show(a.skill_config,{'overrides':{},'extra_tests':[{'id':'sum','values':{'count_a':3,'count_b':7},'expect':'pass','calculated':{'Form!B4':10}}]})
        with patch('app_v06.messagebox.askyesno',return_value=True):a.approve_skill()
        a.show(a.skill_values,{'count_a':12,'count_b':8})
        with patch('app_v06.messagebox.askyesno',return_value=True):a.export_skill()
        out=list((a.ws.root/'cases'/a.case/'05-exports').glob('*/draft.xlsx'));assert len(out)==1;w=load_workbook(out[0]);assert w['Form']['B4'].value==20;w.close()
        with patch('app_v06.messagebox.askyesno',return_value=True):a.revoke_skill()
        assert a.ws.get('skill','M002')['status']=='revoked';root.update()
        print(json.dumps({'status':'passed','tabs':7,'workflow':'DOCX/XLSX discovery, rule proposal, human review, auto-tests, case-bound candidate lookup, Word/Excel draft, revocation','data':'synthetic','dialog_inputs':'mocked; UI widgets and files real'},ensure_ascii=False))
    finally:a.close()
