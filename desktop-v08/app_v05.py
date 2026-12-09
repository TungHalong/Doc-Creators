"""V0.5 desktop: supervised editorial profiles, style audit and scoped learning."""
import json,tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from pathlib import Path
from app_v03 import AppV03
from core import LocalAI,read_document,check_matrix,digest
from style_engine import PROFILES,guidance,audit,structure,apply_structure,propose_lessons,save_lessons,revoke_lesson,scoped_lessons,style_context,check_style_context

class AppV05(AppV03):
    def __init__(self,root,workspace=None):
        self.structure_proposal=None;self.learn_pair_v05=None;self.learn_proposal_v05=None;self.context_manifest=None
        super().__init__(root,workspace or Path.home()/'.doc-creators-v05')
        root.title('DOC CREATORS AI | V0.5')
        self.editorial=ttk.Frame(self.tabs,padding=8);self.tabs.add(self.editorial,text='06  Văn phong & dàn ý')
        top=ttk.Frame(self.editorial);top.pack(fill='x')
        ttk.Label(top,text='Dàn ý nghiệp vụ (khuyến nghị)').pack(side='left')
        self.profile=tk.StringVar();self.profile_box=ttk.Combobox(top,textvariable=self.profile,state='readonly',width=25);self.profile_box.pack(side='left',padx=6)
        self.profile_box.bind('<<ComboboxSelected>>',lambda e:self.profile_changed())
        self.term_query=tk.StringVar();ttk.Entry(top,textvariable=self.term_query,width=22).pack(side='left');self.btn(top,'Tra thuật ngữ / hướng dẫn',self.show_guidance)
        bar=ttk.Frame(self.editorial);bar.pack(fill='x');self.btn(bar,'Lấy dự thảo hiện tại',self.load_draft_text);self.btn(bar,'Mở tài liệu để rà soát',self.open_style_file);self.btn(bar,'Kiểm tra văn phong',self.audit_text);self.btn(bar,'Phân mục ma trận',self.map_rows);self.btn(bar,'Áp dụng dàn ý đã duyệt',self.use_structure)
        body=ttk.Panedwindow(self.editorial,orient='horizontal');body.pack(fill='both',expand=True)
        l=ttk.Frame(body);r=ttk.Frame(body);body.add(l,weight=1);body.add(r,weight=1)
        ttk.Label(l,text='Văn bản kiểm tra (không ghi đè dự thảo)').pack(anchor='w');self.audit_input=self.textbox(l,15);self.audit_input.pack(fill='both',expand=True)
        ttk.Label(r,text='Kết quả đối chiếu / dàn ý / tri thức').pack(anchor='w');self.audit_output=self.textbox(r,15);self.audit_output.pack(fill='both',expand=True)
        b=ttk.Frame(self.editorial);b.pack(fill='x');self.btn(b,'So sánh hai bản đã duyệt',self.style_pair_v05);self.btn(b,'Lưu quy tắc theo phạm vi',self.learn_scoped);self.btn(b,'Xem quy tắc theo phạm vi',self.show_scoped);self.btn(b,'Thu hồi quy tắc',self.revoke_scoped);self.btn(b,'AI biên tập theo văn phong',self.ai_scoped)
        self.meta['kind'].trace_add('write',lambda *_:self.update_profiles());self.meta['relation'].trace_add('write',lambda *_:self.profile_changed());self.update_profiles()
    def invalidate(self):
        super().invalidate();self.structure_proposal=None;self.context_manifest=None
    def profile_changed(self):
        self.structure_proposal=None;self.learn_pair_v05=None;self.learn_proposal_v05=None;self.context_manifest=None
        self.ai_proposal=None;self.revision+=1
    def update_profiles(self):
        if not hasattr(self,'profile_box'):return
        ids=[p['id'] for p in PROFILES.values() if p['kind']==self.meta['kind'].get()];self.profile_box.configure(values=ids)
        if self.profile.get() not in ids:self.profile.set(ids[0] if ids else '')
        self.profile_changed()
    def style_keys(self):return self.meta['kind'].get(),self.meta['relation'].get(),self.profile.get()
    def show_guidance(self):
        k,r,p=self.style_keys();g=guidance(k,r,p,self.term_query.get());lines=[g['notice'],g['relation']['title']+': '+g['relation']['guidance'],'','DÀN Ý']
        for x in g['profiles']:
            lines.append(x['id']+' | '+x['title']);lines.extend('  '+s['id']+': '+s['title']+(' (mục cốt lõi đề xuất)' if s['required'] else '') for s in x['sections'])
        lines+=['','CÁCH DIỄN ĐẠT MINH HỌA']+[x['purpose']+' — '+x['text'] for x in g['phrases']]+['','THUẬT NGỮ']+[x['term']+' — '+x['meaning'] for x in g['terms']];self.show(self.audit_output,'\n'.join(lines))
    def load_draft_text(self):
        if self.draft is None:self.generate()
        self.show(self.audit_input,'\n\n'.join(self.draft['body']))
    def open_style_file(self):
        p=filedialog.askopenfilename(filetypes=[('Tài liệu','*.txt *.docx *.pdf')]);
        if not p:return
        if not messagebox.askyesno('Xác nhận','Tài liệu được phép xử lý cục bộ?'):return
        d=read_document(p)
        if d['warnings']:self.show(self.audit_output,'\n'.join(d['warnings']))
        self.show(self.audit_input,'\n'.join(x['text'] for x in d['segments']))
    def audit_text(self):
        k,r,_=self.style_keys();self.show(self.audit_output,audit(self.value(self.audit_input),k,r))
    def map_rows(self):
        self.require_case()
        if self.ws.regenerate_check(self.case):raise ValueError('Nguồn hồ sơ đã thay đổi')
        if not self.rows or check_matrix(self.rows,self.ws,self.asof.get()):raise ValueError('Cần xác nhận ma trận đầy đủ trước khi phân mục')
        if self.draft is None:self.generate()
        p=PROFILES[self.profile.get()];assign={};options='; '.join(x['id']+' = '+x['title'] for x in p['sections'])
        for row in self.rows:
            s=simpledialog.askstring('Phân mục '+row['task_id'],row['answer'][:300]+'\n'+options)
            if s is None:return
            assign[row['task_id']]=s.strip()
        self.structure_proposal=structure(self.draft,self.profile.get(),assign,self.ws,self.asof.get());self.show(self.audit_output,self.structure_proposal)
    def use_structure(self):
        self.require_case()
        if not self.draft or not self.structure_proposal or self.ws.regenerate_check(self.case):raise ValueError('Chưa có dàn ý đúng phiên bản hồ sơ')
        if not messagebox.askyesno('Đối chiếu','Đã đọc từng mục và đối chiếu ma trận? Áp dụng dàn ý thay cho nội dung dự thảo hiện tại; vẫn là bản nháp.'):return
        self.draft=apply_structure(self.draft,self.structure_proposal,self.ws,self.asof.get(),self.who(),True);self.structure_proposal=None;self.ai_proposal=None;self.revision+=1
        self.show(self.preview,'\n\n'.join(self.draft['body'])+'\n\n'+ '\n'.join(self.draft['warnings']));self.tabs.select(self.d);self.status.set('Đã áp dụng dàn ý; không phát hành.')
    def style_pair_v05(self):
        a=filedialog.askopenfilename(title='Bản trước chỉnh sửa',filetypes=[('Tài liệu','*.txt *.docx *.pdf')]);
        if not a:return
        b=filedialog.askopenfilename(title='Bản sau đã duyệt',filetypes=[('Tài liệu','*.txt *.docx *.pdf')]);
        if not b or not messagebox.askyesno('Xác nhận','Bản sau đã được duyệt và được phép xử lý hai tài liệu?'):return
        txt=lambda p:'\n'.join(x['text'] for x in read_document(p)['segments'])
        before,after=txt(a),txt(b);k,r,p=self.style_keys();self.learn_proposal_v05=propose_lessons(before,after,k,r,p);self.learn_pair_v05=(before,after);self.show(self.audit_output,self.learn_proposal_v05)
    def learn_scoped(self):
        if not self.learn_pair_v05 or not self.learn_proposal_v05:raise ValueError('Chưa có cặp văn bản được đối chiếu')
        p=self.learn_proposal_v05;ids=[x['rule_id'] for x in p['candidates']]
        if not ids:raise ValueError('Không phát hiện quy tắc phù hợp; có thể dùng cơ chế ghi nhận thủ công ở tab 05')
        s=simpledialog.askstring('Quy tắc','Nhập mã quy tắc đã xác nhận, phân cách bằng dấu phẩy',initialvalue=','.join(ids));
        if not s or not messagebox.askyesno('Xác nhận','Đây là quy tắc văn phong tổng quát, đồng ý lưu theo loại/quan hệ/dàn ý?'):return
        save_lessons(self.ws,p,*self.learn_pair_v05,[x.strip() for x in s.split(',') if x.strip()],self.who(),approved=True,consent=True);self.learn_pair_v05=None;self.learn_proposal_v05=None;self.invalidate();self.show_scoped()
    def show_scoped(self):self.show(self.audit_output,scoped_lessons(self.ws,*self.style_keys()))
    def revoke_scoped(self):
        id=simpledialog.askstring('Thu hồi','Mã quy tắc đã lưu');
        if id and messagebox.askyesno('Thu hồi','Tạo phiên bản thu hồi, không xóa lịch sử?'):
            revoke_lesson(self.ws,id,self.who(),approved=True);self.invalidate();self.show_scoped()
    def ai_scoped(self):
        self.require_case()
        if not self.rows or check_matrix(self.rows,self.ws,self.asof.get()) or self.ws.regenerate_check(self.case):raise ValueError('Ma trận chưa đủ hoặc nguồn đã đổi')
        self.generate();draft=self.draft;k,r,p=self.style_keys();rules,manifest=style_context(self.ws,k,r,p);self.context_manifest=manifest;ai=LocalAI(self.model.get());self.tabs.select(self.d);self.run_ai(lambda:ai.compose(draft,rules),self.preview)
    def ai_compose(self):
        self.context_manifest=None;super().ai_compose()
    def apply_ai(self):
        if self.context_manifest is not None:
            self.require_case();check_style_context(self.ws,self.context_manifest)
            if self.ws.regenerate_check(self.case) or check_matrix(self.rows,self.ws,self.asof.get()):raise ValueError('Nguồn hoặc ma trận đã thay đổi')
        super().apply_ai()

if __name__=='__main__':
    root=tk.Tk();AppV05(root);root.mainloop()
