"""Synthetic desktop integration; dialog responses are mocked."""
import json
import sys
import tempfile
import tkinter as tk
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app_v07 import AppV07
from core import confirm_row
from docx import Document
from openpyxl import load_workbook

with tempfile.TemporaryDirectory() as tmp:
    p = Path(tmp)
    root = tk.Tk()
    root.withdraw()
    app = AppV07(root, p / 'workspace')
    root.update()
    try:
        assert len(app.tabs.tabs()) == 8
        app.reviewer.set('Synthetic reviewer')
        app.asof.set('2026-12-09')
        with patch('app.simpledialog.askstring', return_value='Synthetic multi-source case'):
            app.new_case()
        for id, text, role in [('A', 'Yêu cầu lập kế hoạch.\nChỉ để biết.', 'incoming'),
                               ('B', 'Mong nhận ý kiến chính thức.', 'incoming'),
                               ('F', 'Số phiếu: 12', 'facts')]:
            path = p / (id + '.txt')
            path.write_text(text, encoding='utf-8')
            app.ws.import_source(path, id, app.who(), approved=True, role=role)
        app.ws.snapshot(app.case, ['A', 'B', 'F'], app.who())
        app.multi_prepare()
        app.multi_inspect()
        assert not json.loads(app.value(app.multi_result))['ready']
        prop = app.multi_proposal
        cfg = json.loads(app.value(app.multi_config))
        for k, a in prop['anchors'].items():
            if a['role'] != 'incoming':
                continue
            kind = a['suggested']
            cfg['decisions'][k] = {'status': 'action' if kind else 'reference_only', 'reason': 'Synthetic checked', 'kinds': kind, 'condition_evidence': []}
        app.show(app.multi_config, cfg)
        with patch('app_v07.messagebox.askyesno', return_value=True):
            app.multi_accept()
        assert len(app.rows) == 2
        ev = next(a['ref'] for a in prop['anchors'].values() if a['role'] == 'facts')
        app.rows = [confirm_row(r, 'Kết quả A' if r['source']['id'] == 'A' else 'Ý kiến B', [ev], app.who(), app.ws, app.asof.get()) for r in app.rows]
        app.meta['kind'].set('plan')
        for k, v in {'issuer': 'Cơ quan A', 'recipient': 'Cơ quan B', 'subject': 'Thử nghiệm', 'number': '01/KH-GIALAP', 'date': 'Giả lập, ngày 09 tháng 12 năm 2026', 'signer': 'Người ký giả lập'}.items():
            app.meta[k].set(v)
        app.generate()
        assert len(app.draft['matrix']) == 1
        app.export()
        out = list((app.ws.root / 'cases' / app.case / '05-exports').glob('multi-draft-*/draft.docx'))
        assert len(out) == 1
        body = '\n'.join(x.text for x in Document(out[0]).paragraphs)
        assert 'Kết quả A' in body and 'Ý kiến B' not in body
        w = load_workbook(out[0].parent / 'matrix.xlsx')
        assert w.active.max_row == 3
        w.close()
        data = json.loads((out[0].parent / 'case.json').read_text())
        assert len(data['matrix']) == 2 and len(data['draft_matrix']) == 1
        assert (out[0].parent / 'multi-review.json').exists()
        root.update()
        print(json.dumps({'status': 'passed', 'tabs': 8, 'workflow': 'multi-source review, pending gate, human review, product-specific DOCX, complete XLSX matrix and review snapshot', 'data': 'synthetic', 'dialog_inputs': 'mocked; UI widgets and files real'}, ensure_ascii=False))
    finally:
        app.close()
