"""Seven-tab desktop: template skill induction, review, versioning and draft generation."""
import json, tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox
from app_v05 import AppV05
from skill_factory import KINDS, stage, activate, revoke, suggest, generate, model_context, verify_context, propose_values, accept_candidates
from core import LocalAI, check_matrix
from style_engine import style_context

class AppV06(AppV05):
    def __init__(self,root,workspace=None):
        self.skill_manifest=None;self.candidate_proposal=None;self.evidence_bundle=None
        super().__init__(root,workspace or Path.home()/'.doc-creators-v06');root.title('DOC CREATORS AI | V0.6 Skill Factory')
        self.skill_version=None
        self.skill_tab=ttk.Frame(self.tabs,padding=8);self.tabs.add(self.skill_tab,text='07  Tự học mẫu & kỹ năng')
        bar=ttk.Frame(self.skill_tab);bar.pack(fill='x');ttk.Label(bar,text='Mã kỹ năng').pack(side='left');self.skill_id=tk.StringVar(value='M001');ttk.Entry(bar,textvariable=self.skill_id,width=20).pack(side='left')
        ttk.Label(bar,text='Loại').pack(side='left');self.skill_kind=tk.StringVar(value='form');ttk.Combobox(bar,textvariable=self.skill_kind,values=list(KINDS),state='readonly',width=15).pack(side='left')
        self.btn(bar,'Nhập mẫu + tự sinh quy tắc',self.import_skill);self.btn(bar,'Mở kỹ năng',self.open_skill);self.btn(bar,'Danh mục đã duyệt',self.catalog)
        bar2=ttk.Frame(self.skill_tab);bar2.pack(fill='x');self.btn(bar2,'Duyệt quy tắc + chạy test',self.approve_skill);self.btn(bar2,'Sinh bản nháp',self.export_skill);self.btn(bar2,'Thu hồi',self.revoke_skill);self.btn(bar2,'AI biên tập với kỹ năng',self.compose_skill);self.btn(bar2,'Gợi ý dữ liệu từ hồ sơ',self.suggest_values)
        bar3=ttk.Frame(self.skill_tab);bar3.pack(fill='x');self.btn(bar3,'Điền ứng viên đã đối chiếu',self.use_candidates)
        ttk.Label(self.skill_tab,text='Chỉ mẫu được phép, đã loại dữ kiện hồ sơ cũ. Loại: '+', '.join(f'{k}={v[0]}' for k,v in KINDS.items()),wraplength=1130).pack(fill='x')
        ttk.Label(self.skill_tab,text='Quy tắc mới ở trạng thái đề xuất. DOCX/XLSX có thể sinh nháp sau duyệt; PDF/TXT chỉ học cấu trúc. Công thức cần ca kiểm thử kỳ vọng.',wraplength=1130).pack(fill='x')
        pan=ttk.Panedwindow(self.skill_tab,orient='horizontal');pan.pack(fill='both',expand=True);l=ttk.Frame(pan);r=ttk.Frame(pan);pan.add(l,weight=1);pan.add(r,weight=1)
        ttk.Label(l,text='Hồ sơ quy tắc, vị trí và kết quả kiểm thử (chỉ đọc theo DB)').pack(anchor='w');self.skill_view=self.textbox(l,26);self.skill_view.pack(fill='both',expand=True)
        ttk.Label(r,text='Chỉnh quy tắc / ca kiểm thử JSON').pack(anchor='w');self.skill_config=self.textbox(r,14);self.skill_config.pack(fill='both',expand=True)
        ttk.Label(r,text='Dữ liệu hồ sơ mới JSON (không lấy từ ví dụ mẫu)').pack(anchor='w');self.skill_values=self.textbox(r,12);self.skill_values.pack(fill='both',expand=True)
        self.show(self.skill_config,{'overrides':{},'extra_tests':[]})
    def invalidate(self):
        self.skill_manifest=None;super().invalidate()
    def profile_changed(self):
        self.skill_manifest=None;super().profile_changed()
    def ai_compose(self):
        self.skill_manifest=None;super().ai_compose()
    def ai_scoped(self):
        self.skill_manifest=None;super().ai_scoped()
    def compose_skill(self):
        self.require_case();s=self.current_skill();k,r,p=self.style_keys()
        if not self.rows or check_matrix(self.rows,self.ws,self.asof.get()) or self.ws.regenerate_check(self.case):raise ValueError('Ma trận chưa đủ hoặc nguồn đã đổi')
        rules,skill_manifest=model_context(self.ws,s['id'],k);style,style_manifest=style_context(self.ws,k,r,p)
        self.generate();self.skill_manifest=skill_manifest;self.context_manifest=style_manifest;draft=self.draft;ai=LocalAI(self.model.get());self.tabs.select(self.d);self.run_ai(lambda:ai.compose(draft,style+rules),self.preview)
    def apply_ai(self):
        if self.skill_manifest is not None:verify_context(self.ws,self.skill_manifest)
        super().apply_ai()
    def current_skill(self):
        s=self.ws.get('skill',self.skill_id.get());
        if self.skill_version!=(s['id'],s['version'],s['digest']):raise ValueError('Mở lại đúng phiên bản kỹ năng trước khi thao tác')
        return s
    def show_skill(self):
        self.candidate_proposal=None;self.evidence_bundle=None;s=self.ws.get('skill',self.skill_id.get());self.skill_version=(s['id'],s['version'],s['digest']);self.skill_kind.set(s['profile']['kind']);self.show(self.skill_view,s);self.show(self.skill_values,{f['id']:None for f in s['profile']['fields']});self.show(self.skill_config,{'overrides':{},'extra_tests':[]})
    def import_skill(self):
        p=filedialog.askopenfilename(filetypes=[('Mẫu','*.docx *.xlsx *.pdf *.txt')]);
        if not p:return
        if not messagebox.askyesno('Xác nhận','Mẫu này được phép lưu và xử lý trên thiết bị? Nhập lại cùng mã sẽ làm phiên bản trước không còn áp dụng cho hồ sơ mới.'):return
        stage(self.ws,self.skill_id.get(),p,self.who(),permitted=True);self.show_skill();self.status.set('Đã tự sinh đề xuất quy tắc; chưa được dùng để tạo văn bản.')
    def open_skill(self):self.show_skill()
    def catalog(self):self.show(self.skill_view,suggest(self.ws,self.skill_kind.get()))
    def approve_skill(self):
        s=self.current_skill();cfg=json.loads(self.value(self.skill_config))
        if not isinstance(cfg,dict) or set(cfg)-{'overrides','extra_tests'}:raise ValueError('Cấu hình chỉ có overrides và extra_tests')
        if not messagebox.askyesno('Duyệt kỹ năng','Đã đối chiếu loại, trường, công thức và dữ kiện tĩnh; mẫu không chứa dữ kiện hồ sơ cũ? Ca kiểm thử bổ sung chỉ dùng dữ liệu giả lập?'):return
        activate(self.ws,s['id'],s['version'],self.who(),self.skill_kind.get(),cfg.get('overrides'),cfg.get('extra_tests',[]),approved=True,clean_template=True);self.show_skill();self.status.set('Đã lưu phiên bản kỹ năng đã duyệt; chưa thẩm định pháp lý.')
    def suggest_values(self):
        s=self.current_skill();self.require_case();self.candidate_proposal=propose_values(self.ws,s['id'],self.case,self.asof.get());self.evidence_bundle=None;self.show(self.skill_view,self.candidate_proposal)
        self.status.set('Đã tìm ứng viên theo nhãn; đối chiếu và nhập vào JSON, không tự điền.')
    def use_candidates(self):
        s=self.current_skill();self.require_case();p=self.candidate_proposal
        if not p or p['case']!=self.case or p['skill']['id']!=s['id'] or p['skill']['version']!=s['version']:raise ValueError('Tìm lại ứng viên đúng hồ sơ và phiên bản')
        if not messagebox.askyesno('Đối chiếu','Đã đọc và xác nhận các ứng viên duy nhất? Trường thiếu/mâu thuẫn giữ nguyên; các ứng viên đã chọn thay giá trị đang nhập.'):return
        values,bundle=accept_candidates(self.ws,p,self.asof.get(),confirmed=True)
        current=json.loads(self.value(self.skill_values));current.update(values);self.show(self.skill_values,current);self.evidence_bundle=bundle;self.status.set('Đã điền ứng viên được xác nhận; trường còn lại cần nhập hoặc đối chiếu.')
    def export_skill(self):
        s=self.current_skill();self.require_case();values=json.loads(self.value(self.skill_values));
        if self.ws.regenerate_check(self.case):raise ValueError('Nguồn hồ sơ đã đổi; cập nhật và đối chiếu lại trước khi xuất')
        if not messagebox.askyesno('Sinh nháp','Đã đối chiếu mọi dữ liệu với hồ sơ hiện tại? Sản phẩm chỉ là bản nháp.'):return
        if self.evidence_bundle and (self.evidence_bundle['proposal']['case']!=self.case or self.evidence_bundle['as_of']!=self.asof.get()):raise ValueError('Căn cứ không còn thuộc đúng hồ sơ/ngày đối chiếu; mở lại kỹ năng')
        p=generate(self.ws,s['id'],s['version'],values,self.ws.root/'cases'/self.case/'05-exports',self.who(),confirmed=True,evidence_bundle=self.evidence_bundle);self.status.set('Đã tạo: '+str(p));self.show(self.skill_view,json.loads((p/'manifest.json').read_text(encoding='utf-8')))
    def revoke_skill(self):
        s=self.current_skill()
        if not messagebox.askyesno('Thu hồi','Ngừng áp dụng kỹ năng này cho hồ sơ mới?'):return
        revoke(self.ws,s['id'],self.who(),approved=True);self.show_skill()

if __name__=='__main__':
    root=tk.Tk();AppV06(root);root.mainloop()
