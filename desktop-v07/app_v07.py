"""Eight-tab desktop with explicit multi-source review and coverage gate."""
import json
import uuid
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from app_v06 import AppV06
from core import create_draft, export_docx, export_matrix, validate_docx
from multi_review import prepare_review, empty_review, inspect_review, save_review, product_rows


class AppV07(AppV06):
    def __init__(self, root, workspace=None):
        self.multi_proposal = None
        super().__init__(root, workspace or Path.home() / '.doc-creators-v07')
        root.title('DOC CREATORS AI | V0.7')
        self.multi_tab = ttk.Frame(self.tabs, padding=8)
        self.tabs.add(self.multi_tab, text='08  Đối chiếu đa nguồn')
        bar = ttk.Frame(self.multi_tab)
        bar.pack(fill='x')
        self.btn(bar, 'Phân tích nguồn hồ sơ', self.multi_prepare)
        self.btn(bar, 'Kiểm tra đối chiếu', self.multi_inspect)
        self.btn(bar, 'Lưu + chuyển ma trận', self.multi_accept)
        ttk.Label(self.multi_tab, text='Đọc từng đoạn văn bản đến. Chỉ xác nhận quan hệ, điều kiện, phạm vi và mâu thuẫn đã đối chiếu. Sửa JSON bên phải; mã loại theo tab 05. Mọi kết quả chỉ là dự thảo.', wraplength=1150).pack(fill='x')
        pan = ttk.Panedwindow(self.multi_tab, orient='horizontal')
        pan.pack(fill='both', expand=True)
        left = ttk.Frame(pan)
        right = ttk.Frame(pan)
        pan.add(left, weight=1)
        pan.add(right, weight=1)
        ttk.Label(left, text='Nguồn, mã đoạn và cảnh báo').pack(anchor='w')
        self.multi_sources = self.textbox(left, 24)
        self.multi_sources.pack(fill='both', expand=True)
        ttk.Label(right, text='Quyết định đối chiếu (JSON)').pack(anchor='w')
        self.multi_config = self.textbox(right, 24)
        self.multi_config.pack(fill='both', expand=True)
        self.multi_result = self.textbox(self.multi_tab, 9)
        self.multi_result.pack(fill='both', expand=True)

    def multi_prepare(self):
        self.require_case()
        if self.multi_proposal is not None and not messagebox.askyesno('Phân tích lại', 'Thay cấu hình đối chiếu đang sửa?'):
            return
        self.multi_proposal = prepare_review(self.ws, self.case, self.asof.get())
        self.show(self.multi_sources, self.multi_proposal)
        self.show(self.multi_config, empty_review(self.multi_proposal))
        self.show(self.multi_result, 'Chưa xác nhận bất kỳ yêu cầu nào.')

    def multi_inputs(self):
        self.require_case()
        p = self.multi_proposal
        if not p or p['case'] != self.case or p['as_of'] != self.asof.get():
            raise ValueError('Phân tích lại đúng hồ sơ và ngày đối chiếu')
        return p, json.loads(self.value(self.multi_config))

    def multi_inspect(self):
        p, c = self.multi_inputs()
        self.show(self.multi_result, inspect_review(self.ws, p, c))

    def multi_accept(self):
        p, c = self.multi_inputs()
        report = inspect_review(self.ws, p, c)
        self.show(self.multi_result, report)
        if not report['ready']:
            raise ValueError('Còn nội dung chưa giải quyết; xem kết quả kiểm tra')
        if not messagebox.askyesno('Đối chiếu toàn hồ sơ', 'Đã đọc toàn văn, xác nhận thẩm quyền, quan hệ, dữ kiện và điều kiện? Thao tác thay ma trận hiện tại; chỉ tạo dòng chờ trả lời.'):
            return
        save_review(self.ws, p, c, self.who(), confirmed=True)
        self.rows = report['rows']
        self.invalidate()
        self.refresh_rows()
        self.tabs.select(self.m)
        self.status.set('Đã chuyển ma trận đa nguồn; chưa duyệt nội dung trả lời.')

    def reviewed_plan(self):
        self.require_case()
        try:
            return self.ws.get('plan', self.case + '-multi-v07')
        except KeyError:
            return None

    def generate(self):
        saved = self.reviewed_plan()
        if saved is None:
            return super().generate()
        meta = {k: v.get() for k, v in self.meta.items()}
        subset = product_rows(self.ws, self.case, self.asof.get(), self.rows, meta['kind'])
        self.draft = create_draft(meta, subset, self.ws, self.asof.get())
        self.draft['multi_review'] = {'version': saved['version'], 'digest': saved['digest']}
        self.show(self.preview, '\n\n'.join(self.draft['body'] + self.draft['warnings']))
        self.status.set('Bản nháp theo loại văn bản; không đưa số liệu tổng hợp chưa gắn vào ma trận.')

    def export(self):
        saved = self.reviewed_plan()
        if saved is None:
            return super().export()
        meta = {k: v.get() for k, v in self.meta.items()}
        subset = product_rows(self.ws, self.case, self.asof.get(), self.rows, meta['kind'])
        if self.draft is None:
            self.generate()
        if self.draft['matrix'] != subset or self.draft['meta'] != meta or self.draft.get('multi_review') != {'version': saved['version'], 'digest': saved['digest']}:
            raise ValueError('Dự thảo không còn đúng phiên bản ma trận; sinh lại')
        p = self.ws.root / 'cases' / self.case / '05-exports' / ('multi-draft-' + uuid.uuid4().hex[:10])
        p.mkdir()
        export_docx(self.draft, p / 'draft.docx')
        export_matrix(self.rows, p / 'matrix.xlsx')
        data = {**self.draft, 'case': self.case, 'source_ids': [s['id'] for s in saved['proposal']['sources']], 'draft_matrix': subset, 'matrix': self.rows}
        (p / 'case.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
        (p / 'multi-review.json').write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding='utf-8')
        (p / 'validation.json').write_text(json.dumps(validate_docx(p / 'draft.docx'), ensure_ascii=False, indent=2), encoding='utf-8')
        self.status.set('Đã lưu bộ hồ sơ dự thảo đa nguồn: ' + str(p))


if __name__ == '__main__':
    root = tk.Tk()
    AppV07(root)
    root.mainloop()
