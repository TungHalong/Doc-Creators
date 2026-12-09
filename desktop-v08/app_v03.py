"""Extended desktop app: case reasoning, proposed outputs and supervised learning."""
import json, tkinter as tk, uuid
from pathlib import Path
from tkinter import ttk, filedialog, messagebox, simpledialog
from app import App
from core import read_document, LocalAI, KINDS
from semantic import LocalEmbedding
from reasoning import prepare, propose_case, accept_plan, CaseAI, workflow_record, compare_approved, propose_style, approve_style, PRODUCTS, add_manual_candidate

class AppV03(App):
    def __init__(self,root,workspace=None):
        self.plan=None;self.style_pair=None;self.style_proposal=None
        super().__init__(root,workspace or Path.home()/'.doc-creators-v03')
        root.title('DOC CREATORS AI | V0.3')
        self.p=ttk.Frame(self.tabs,padding=10);self.tabs.add(self.p,text='05  AI tham mưu & học tập')
        bar=ttk.Frame(self.p);bar.pack(fill='x')
        self.btn(bar,'Phân tích toàn hồ sơ',self.plan_rules);self.btn(bar,'AI suy luận đa nguồn',self.plan_ai);self.btn(bar,'Chọn yêu cầu đưa vào ma trận',self.use_plan);self.btn(bar,'Bổ sung yêu cầu bỏ sót',self.add_missing);self.btn(bar,'Lưu quy trình đã duyệt',self.add_workflow)
        self.semantic=tk.BooleanVar(value=False);ttk.Checkbutton(self.p,text='Tra cứu ngữ nghĩa (Ollama qwen3-embedding:0.6b, tùy chọn)',variable=self.semantic).pack(anchor='w')
        self.plan_text=self.textbox(self.p,15);self.plan_text.pack(fill='both',expand=True,pady=4)
        ttk.Label(self.p,text='Chọn yêu cầu thuộc phạm vi đơn vị (Ctrl/Command chọn nhiều dòng)').pack(anchor='w')
        self.plan_list=tk.Listbox(self.p,height=7,selectmode='extended',exportselection=False);self.plan_list.pack(fill='x')
        learn=ttk.Frame(self.p);learn.pack(fill='x');self.btn(learn,'Đối chiếu bản đã duyệt',self.load_style);self.btn(learn,'AI đề xuất quy tắc hành văn',self.ai_style);self.btn(learn,'Xác nhận quy tắc để lưu',self.save_style)
        self.style_text=self.textbox(self.p,8);self.style_text.pack(fill='both',expand=True)
    def invalidate(self):
        super().invalidate();self.plan=None
        if hasattr(self,'plan_list'):self.plan_list.delete(0,'end')
    def render_plan(self,plan):
        self.plan=plan;self.plan_list.delete(0,'end')
        lines=['ĐỀ XUẤT XỬ LÝ HỒ SƠ (CHƯA DUYỆT)',plan['warning'],'','VĂN BẢN ĐỀ XUẤT']
        lines.extend(p['title']+' — yêu cầu '+', '.join(p['task_ids']) for p in plan['products'])
        lines+=['','CĂN CỨ VÀ MỤC ĐÍCH TỪNG YÊU CẦU']
        for row in plan['tasks']:
            lines.append(row['task_id']+' | '+row['purpose']);lines.append('Nguồn: '+row['source']['id']+' / '+row['source']['locator']+' — '+row['quote'])
            lines.extend('  Liên quan: '+r['id']+' / '+r['locator']+' — '+r['quote'] for r in row['related'])
        lines+=['','ĐOẠN CHƯA PHÂN LOẠI — ĐỌC VÀ KIỂM TRA']
        lines.extend(str(i+1)+'. '+r['id']+' / '+r['locator']+' — '+r['quote'] for i,r in enumerate(plan['unclassified']))
        lines+=['','QUY TRÌNH ĐÃ DUYỆT CÓ THỂ THAM KHẢO']
        for w in plan['workflow_suggestions']:lines.append(w['id']+' | '+w['kind']+' | '+'; '.join(w['steps']))
        self.show(self.plan_text,'\n'.join(lines))
        for row in plan['tasks']:self.plan_list.insert('end',row['task_id']+' | '+row['scope']+' | '+row['quote'])
        self.tabs.select(self.p)
    def plan_rules(self):
        self.require_case();self.render_plan(propose_case(prepare(self.ws,self.case,self.asof.get())));self.status.set('Đề xuất bằng quy tắc; cần đọc toàn văn và chọn phạm vi.')
    def plan_ai(self):
        self.require_case();context=prepare(self.ws,self.case,self.asof.get());ai=CaseAI(self.model.get(),embedder=LocalEmbedding() if self.semantic.get() else None);self.plan=None;self.plan_list.delete(0,'end');self.run_ai(lambda:propose_case(context,ai),self.plan_text)
    def add_missing(self):
        if not self.plan or not self.plan['unclassified']:raise ValueError('Chưa có đoạn chưa phân loại')
        index=simpledialog.askinteger('Bổ sung','Số thứ tự đoạn chưa phân loại',minvalue=1,maxvalue=len(self.plan['unclassified']))
        if index is None:return
        kind=simpledialog.askstring('Văn bản đề xuất','Nhập mã loại: '+', '.join(k+' = '+v for k,v in PRODUCTS.items()))
        if not kind:return
        if not messagebox.askyesno('Xác nhận','Đoạn nguồn này chứa yêu cầu cần xem xét; loại văn bản mới chỉ là đề xuất?'):return
        self.render_plan(add_manual_candidate(self.ws,self.plan,self.case,self.asof.get(),index-1,kind.strip(),self.who(),confirmed=True))
    def use_plan(self):
        if self.plan is None:raise ValueError('Chưa có đề xuất đúng phiên bản')
        ids=[self.plan['tasks'][i]['task_id'] for i in self.plan_list.curselection()]
        if not ids:raise ValueError('Chọn yêu cầu thuộc phạm vi đơn vị')
        if not messagebox.askyesno('Đối chiếu','Đã đọc toàn bộ văn bản, xác nhận thẩm quyền và các yêu cầu chọn? Thao tác này thay ma trận hiện tại; các dòng mới vẫn chờ trả lời.'):return
        self.rows=accept_plan(self.ws,self.plan,self.case,self.asof.get(),ids,self.who(),confirmed=True);self.invalidate();self.refresh_rows();self.tabs.select(self.m);self.status.set('Đã chuyển yêu cầu được chọn; chưa xác nhận nội dung trả lời.')
    def add_workflow(self):
        kind=self.meta['kind'].get();trigger=simpledialog.askstring('Quy trình','Tình huống áp dụng (không ghi dữ kiện vụ việc)');
        if not trigger:return
        steps=simpledialog.askstring('Quy trình','Các bước nghiệp vụ đã duyệt; phân cách bằng dấu ;');
        if not steps or not messagebox.askyesno('Xác nhận','Đây là quy trình đã được xác nhận, được phép lưu, không chứa dữ kiện vụ việc?'):return
        workflow_record(self.ws,'W'+uuid.uuid4().hex[:12],kind,trigger,[x.strip() for x in steps.split(';') if x.strip()],self.who(),approved=True,consent=True);self.invalidate();self.status.set('Đã lưu quy trình để tra cứu các hồ sơ tương tự.')
    def load_style(self):
        a=filedialog.askopenfilename(title='Bản trước chỉnh sửa',filetypes=[('Tài liệu','*.txt *.docx *.pdf')]);
        if not a:return
        b=filedialog.askopenfilename(title='Bản đã duyệt',filetypes=[('Tài liệu','*.txt *.docx *.pdf')]);
        if not b:return
        if not messagebox.askyesno('Xác nhận','Bản sau đã được duyệt và cả hai tài liệu được phép xử lý cục bộ?'):return
        txt=lambda p:'\n'.join(x['text'] for x in read_document(p)['segments']);before,after=txt(a),txt(b);self.style_pair=(before,after,self.meta['kind'].get());self.style_proposal=None;self.invalidate();self.show(self.style_text,compare_approved(before,after))
    def ai_style(self):
        if not self.style_pair:raise ValueError('Chưa có cặp bản trước/sau')
        a,b,k=self.style_pair;ai=LocalAI(self.model.get());self.style_proposal=None;self.run_ai(lambda:propose_style(ai,a,b,k),self.style_text)
    def save_style(self):
        if not self.style_pair or not self.style_proposal:raise ValueError('Chưa có đề xuất quy tắc')
        a,b,k=self.style_pair;r=simpledialog.askstring('Quy tắc đã duyệt','Nhập/chỉnh quy tắc tổng quát, phân cách bằng dấu ;',initialvalue='; '.join(self.style_proposal['rules']))
        if not r or not messagebox.askyesno('Xác nhận','Đã xác minh quy tắc không chứa dữ kiện cá biệt, đồng ý lưu?'):return
        approve_style(self.ws,self.style_proposal,a,b,[x.strip() for x in r.split(';') if x.strip()],self.who(),approved=True,consent=True);self.invalidate();self.style_proposal=None;self.status.set('Đã ghi nhận quy tắc hành văn đã duyệt.')
    def poll(self):
        import queue
        try:
            rev,target,v,e=self.events.get_nowait();self.busy=False
            if rev!=self.revision:self.status.set('Dữ liệu thay đổi; bỏ đề xuất AI cũ.')
            elif e:self.status.set('AI chưa khả dụng: '+e)
            else:
                if target is self.plan_text:self.render_plan(v)
                elif target is self.style_text:self.style_proposal=v;self.show(target,v)
                else:
                    if target is self.preview:self.ai_proposal=v
                    self.show(target,v)
                self.status.set('Đề xuất AI chưa duyệt; không tự áp dụng.')
        except queue.Empty:pass
        self.root.after(100,self.poll)

if __name__=='__main__':
    root=tk.Tk();AppV03(root);root.mainloop()
