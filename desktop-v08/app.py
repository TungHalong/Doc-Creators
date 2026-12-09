"""Tk desktop workspace; no network by default, local model only on explicit request."""
import json, queue, threading, tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from datetime import date
from pathlib import Path
from core import *

class App:
    workspace_factory=Workspace
    def __init__(self,root,workspace=None):
        self.root=root;self.ws=self.workspace_factory(workspace or Path.home()/'.doc-creators-v02');self.rows=[];self.summary=[];self.case=None;self.source_ids=[];self.draft=None;self.revision=0;self.busy=False;self.events=queue.Queue();self.hits=[];self.selected_evidence=[];self.ai_proposal=None
        root.title('DOC CREATORS AI | V0.2');root.geometry('1240x820');root.minsize(900,620)
        style=ttk.Style(root);style.theme_use('clam');style.configure('TButton',padding=5);style.configure('TLabel',padding=2)
        head=ttk.Frame(root,padding=12);head.pack(fill='x');ttk.Label(head,text='DOC CREATORS AI',font=('Arial',22,'bold'),foreground='#28574c').pack(side='left');ttk.Label(head,text='OFFLINE  |  BẢN DỰ THẢO',foreground='#864b29').pack(side='right')
        self.status=tk.StringVar(value='Chỉ dùng dữ liệu giả lập hoặc tài liệu công khai; không tự phát hành.');ttk.Label(root,textvariable=self.status,wraplength=1150,padding=6).pack(side='bottom',fill='x')
        self.tabs=ttk.Notebook(root);self.tabs.pack(fill='both',expand=True,padx=12,pady=8)
        self.s=ttk.Frame(self.tabs,padding=10);self.m=ttk.Frame(self.tabs,padding=10);self.d=ttk.Frame(self.tabs,padding=10);self.k=ttk.Frame(self.tabs,padding=10)
        for f,t in [(self.s,'01  Hồ sơ & nguồn'),(self.m,'02  Ma trận trả lời'),(self.d,'03  Báo cáo & phúc đáp'),(self.k,'04  Tri thức & mẫu')]:self.tabs.add(f,text=t)
        top=ttk.Frame(self.s);top.pack(fill='x');self.reviewer=tk.StringVar();self.asof=tk.StringVar(value=date.today().isoformat());self.role=tk.StringVar(value='incoming');self.model=tk.StringVar(value='qwen3.5:4b')
        for t,v in [('Người xác nhận',self.reviewer),('Ngày đối chiếu ISO',self.asof),('Mô hình Ollama',self.model)]:ttk.Label(top,text=t).pack(side='left');ttk.Entry(top,textvariable=v,width=19).pack(side='left',padx=3)
        toolbar=ttk.Frame(self.s);toolbar.pack(fill='x',pady=6)
        self.btn(toolbar,'Tạo hồ sơ',self.new_case);self.btn(toolbar,'Mở hồ sơ JSON',self.load_case);ttk.Combobox(toolbar,textvariable=self.role,values=['incoming','reference','facts'],state='readonly',width=13).pack(side='left',padx=5);self.btn(toolbar,'Nhập tài liệu',self.import_docs);self.btn(toolbar,'Phân tích yêu cầu',self.analyze);self.btn(toolbar,'AI suy luận',self.ai_reason);self.btn(toolbar,'Kiểm tra thay đổi',self.regen)
        self.source_list=ttk.Treeview(self.s,columns=('version','role','filename','status'),height=10,show='tree headings',selectmode='extended');self.source_list.heading('#0',text='Mã');self.source_list.column('#0',width=135)
        for c,t,w in [('version','Phiên bản',70),('role','Vai trò',100),('filename','Tên tệp',340),('status','Trạng thái',95)]:self.source_list.heading(c,text=t);self.source_list.column(c,width=w)
        self.source_list.pack(fill='x');self.source_list.bind('<<TreeviewSelect>>',lambda e:self.show_source())
        self.source_preview=self.textbox(self.s,12);self.source_preview.pack(fill='both',expand=True,pady=6)
        self.btn(self.s,'Tổng hợp Excel theo cột',self.survey)
        mbar=ttk.Frame(self.m);mbar.pack(fill='x');self.btn(mbar,'Thêm yêu cầu từ nguồn đã chọn',self.analyze);self.btn(mbar,'Kiểm tra ma trận',self.check);self.btn(mbar,'Xuất Excel ma trận',self.save_matrix)
        self.task_list=ttk.Treeview(self.m,columns=('requirement','status'),height=9,show='tree headings');self.task_list.heading('#0',text='Mã');self.task_list.column('#0',width=85);self.task_list.heading('requirement',text='Yêu cầu nguyên văn');self.task_list.column('requirement',width=800);self.task_list.heading('status',text='Trạng thái');self.task_list.column('status',width=100);self.task_list.pack(fill='x');self.task_list.bind('<<TreeviewSelect>>',lambda e:self.show_task())
        body=ttk.Panedwindow(self.m,orient='horizontal');body.pack(fill='both',expand=True,pady=5);l=ttk.Frame(body);r=ttk.Frame(body);body.add(l,weight=1);body.add(r,weight=1)
        ttk.Label(l,text='Yêu cầu và vị trí nguồn').pack(anchor='w');self.requirement=self.textbox(l,5);self.requirement.pack(fill='x');ttk.Label(l,text='Nội dung trả lời / kết quả đã xác minh').pack(anchor='w');self.answer=self.textbox(l,7);self.answer.pack(fill='both',expand=True);self.btn(l,'Xác nhận dòng & căn cứ',self.confirm_task)
        ttk.Label(r,text='Tra cứu căn cứ từ kho nguồn').pack(anchor='w');self.query=tk.StringVar();ttk.Entry(r,textvariable=self.query).pack(fill='x');self.btn(r,'Tìm đoạn nguồn',self.search);self.hit_list=tk.Listbox(r,height=7,exportselection=False,selectmode='extended');self.hit_list.pack(fill='both',expand=True);self.btn(r,'Gắn căn cứ đã chọn',self.add_evidence);self.ev_preview=self.textbox(r,5);self.ev_preview.pack(fill='x');self.btn(r,'Bỏ căn cứ đang gắn',self.clear_evidence)
        fields=ttk.Frame(self.d);fields.pack(fill='x');self.meta={}
        for i,(key,label) in enumerate([('kind','Loại văn bản'),('relation','Quan hệ'),('issuer','Cơ quan ban hành'),('recipient','Nơi nhận'),('subject','Trích yếu'),('incoming_number','Số văn bản đến'),('number','Số dự thảo'),('date','Địa danh, ngày tháng'),('signer','Người ký')]):
            v=tk.StringVar(value={'kind':'report','relation':'up'}.get(key,''));self.meta[key]=v;ttk.Label(fields,text=label).grid(row=i//2,column=(i%2)*2,sticky='w',padx=3,pady=3)
            if key in ('kind','relation'):e=ttk.Combobox(fields,textvariable=v,values=list(KINDS) if key=='kind' else ['up','peer','down'],state='readonly')
            else:e=ttk.Entry(fields,textvariable=v)
            e.grid(row=i//2,column=(i%2)*2+1,sticky='ew',padx=3,pady=3);v.trace_add('write',lambda *_:self.invalidate())
        fields.columnconfigure(1,weight=1);fields.columnconfigure(3,weight=1)
        bar=ttk.Frame(self.d);bar.pack(fill='x');self.btn(bar,'Sinh dự thảo từ ma trận',self.generate);self.btn(bar,'AI biên tập đề xuất',self.ai_compose);self.btn(bar,'Áp dụng AI đã đối chiếu',self.apply_ai);self.btn(bar,'Xuất bộ hồ sơ nháp',self.export);self.btn(bar,'Kiểm tra tệp Word',self.check_word)
        self.preview=self.textbox(self.d,20);self.preview.pack(fill='both',expand=True,pady=6)
        tbar=ttk.Frame(self.k);tbar.pack(fill='x');self.btn(tbar,'Nhập / cập nhật mẫu DOCX',self.template);self.btn(tbar,'Điền mẫu đã học',self.fill);self.btn(tbar,'Ghi nhận bản đã duyệt',self.learn);self.btn(tbar,'Nạp cấu hình cơ quan',self.org);self.btn(tbar,'Gợi ý nơi nhận',self.recipients);self.btn(tbar,'Xem kho tri thức',self.knowledge)
        self.kpreview=self.textbox(self.k,22);self.kpreview.pack(fill='both',expand=True,pady=6)
        self.asof.trace_add('write',lambda *_:self.invalidate());root.protocol('WM_DELETE_WINDOW',self.close);self.refresh();root.after(100,self.poll)
    def btn(self,parent,label,fn):ttk.Button(parent,text=label,command=lambda:self.guard(fn)).pack(side='left',padx=3,pady=3)
    def textbox(self,p,h):return tk.Text(p,height=h,wrap='word',font=('Arial',11),undo=True)
    def value(self,t):return t.get('1.0','end-1c')
    def show(self,t,data):t.delete('1.0','end');t.insert('1.0',data if isinstance(data,str) else json.dumps(data,ensure_ascii=False,indent=2))
    def guard(self,fn):
        try:fn()
        except Exception as e:messagebox.showerror('Không thực hiện được',str(e))
    def who(self):
        x=self.reviewer.get().strip()
        if not x:raise ValueError('Nhập người xác nhận ở thẻ Hồ sơ & nguồn')
        return x
    def invalidate(self):self.revision+=1;self.draft=None;self.ai_proposal=None
    def require_case(self):
        if not self.case:raise ValueError('Tạo hoặc mở hồ sơ trước')
    def refresh(self):
        self.source_list.delete(*self.source_list.get_children())
        for s in self.ws.latest('source'):self.source_list.insert('', 'end',iid=s['id'],text=s['id'],values=(s['version'],s['role'],s['filename'],s['status']))
    def refresh_rows(self):
        self.task_list.delete(*self.task_list.get_children())
        for r in self.rows:self.task_list.insert('', 'end',iid=r['task_id'],text=r['task_id'],values=(r['requirement'],r['status']))
    def new_case(self):
        title=simpledialog.askstring('Tạo hồ sơ','Tên hồ sơ (giả lập)')
        if not title:return
        self.case,p=self.ws.create_case(title,self.who());self.rows=[];self.source_ids=[];self.summary=[]
        for k,v in self.meta.items():v.set({'kind':'report','relation':'up'}.get(k,''))
        self.invalidate();self.refresh_rows();self.status.set('Hồ sơ mới: '+self.case)
    def load_case(self):
        p=filedialog.askopenfilename(filetypes=[('Hồ sơ JSON','*.json')]);
        if not p:return
        data=json.loads(Path(p).read_text(encoding='utf-8'));case=data['case'];self.ws.get('case',case);self.case=case;self.rows=data['matrix'];self.source_ids=data['source_ids'];self.summary=data.get('summary',[])
        for k,v in data['meta'].items():
            if k in self.meta:self.meta[k].set(v)
        self.invalidate();self.refresh_rows();self.status.set('Đã mở hồ sơ; cần kiểm tra lại phiên bản và ma trận.')
    def import_docs(self):
        self.require_case();r=self.who();paths=filedialog.askopenfilenames(filetypes=[('Tài liệu','*.txt *.docx *.pdf *.xlsx')]);
        if not paths:return
        if not messagebox.askyesno('Xác nhận','Các tài liệu này được phép lưu cục bộ và đã được đối chiếu nội dung?'):return
        for p in paths:
            # Stable source identifier from filename; confirm before creating a new version.
            sid='S'+hash_bytes(((self.case+'|') if getattr(self.ws,'case_only',False) else '').encode()+Path(p).name.encode())[:16 if getattr(self.ws,'case_only',False) else 12]
            try:old=self.ws.get('source',sid)
            except KeyError:old=None
            if old and not messagebox.askyesno('Phiên bản nguồn',f'{Path(p).name} đã có. Tạo phiên bản mới?'):continue
            number=simpledialog.askstring('Số hiệu',f'{Path(p).name}: số hiệu đã đối chiếu (nếu có)') or ''
            start=end=''
            if self.role.get()=='reference':
                start=simpledialog.askstring('Hiệu lực','Ngày bắt đầu hiệu lực YYYY-MM-DD (để trống nếu không áp dụng)') or ''
                end=simpledialog.askstring('Hiệu lực','Ngày hết hiệu lực YYYY-MM-DD (để trống nếu không áp dụng)') or ''
            self.ws.import_source(p,sid,r,number,start,end,approved=True,role=self.role.get());
            if sid not in self.source_ids:self.source_ids.append(sid)
        self.ws.snapshot(self.case,self.source_ids,r);self.invalidate();self.refresh();self.status.set('Đã nhập nguồn; cần xác minh cảnh báo đọc tệp và đối chiếu ma trận.')
    def show_source(self):
        sel=self.source_list.selection()
        if sel:
            s=self.ws.get('source',sel[0]);self.show(self.source_preview,'\n'.join(s['warnings'])+'\n\n'+'\n'.join(x['locator']+' | '+x['text'] for x in s['segments']))
    def incoming_refs(self):
        ids=[i for i in (self.source_list.selection() or self.source_ids) if i in self.source_ids and self.ws.get('source',i)['role']=='incoming'];return self.ws.source_refs(ids,self.asof.get())
    def analyze(self):
        self.require_case();refs=self.incoming_refs()
        if not refs:raise ValueError('Chọn nguồn incoming trong hồ sơ')
        if self.rows and not messagebox.askyesno('Tạo lại ma trận','Thay ma trận cũ bằng yêu cầu trích xuất lại?'):return
        self.rows=extract_tasks(refs);self.invalidate();self.refresh_rows();suggestions=classify(' '.join(x['quote'] for x in refs));self.status.set('Đề xuất loại: '+', '.join(suggestions)+' | '+str(len(self.rows))+' yêu cầu, cần đối chiếu đủ với văn bản nguồn.');self.tabs.select(self.m)
    def show_task(self):
        s=self.task_list.selection()
        if not s:return
        r=next(x for x in self.rows if x['task_id']==s[0]);self.show(self.requirement,r['requirement']+'\n'+canon(r['source']));self.show(self.answer,r['answer']);self.selected_evidence=list(r['evidence']);self.show(self.ev_preview,self.selected_evidence)
    def search(self):
        self.require_case();self.hits=self.ws.search(self.query.get(),self.asof.get(),30,source_ids=self.source_ids);self.hit_list.delete(0,'end')
        for x in self.hits:self.hit_list.insert('end',f"{x['id']} v{x['version']} {x['locator']} | {x['quote'][:160]}")
    def add_evidence(self):
        for i in self.hit_list.curselection():
            h=self.hits[i];h={k:v for k,v in h.items() if k!='score'}
            if h not in self.selected_evidence:self.selected_evidence.append(h)
        self.show(self.ev_preview,self.selected_evidence)
    def clear_evidence(self):self.selected_evidence=[];self.show(self.ev_preview,[])
    def confirm_task(self):
        s=self.task_list.selection()
        if not s:raise ValueError('Chọn một yêu cầu')
        r=self.who();i=next(i for i,x in enumerate(self.rows) if x['task_id']==s[0]);self.rows[i]=confirm_row(self.rows[i],self.value(self.answer),self.selected_evidence,r,self.ws,self.asof.get());self.invalidate();self.refresh_rows();self.task_list.selection_set(s[0]);self.status.set('Đã xác nhận một dòng; chưa phê duyệt văn bản.')
    def check(self):self.status.set(' | '.join(check_matrix(self.rows,self.ws,self.asof.get())) or 'Các dòng hiện có khớp nguồn. Cần kiểm tra độ đầy đủ.')
    def regen(self):self.require_case();self.status.set('Nguồn đã đổi: '+', '.join(self.ws.regenerate_check(self.case)))
    def survey(self):
        p=filedialog.askopenfilename(filetypes=[('Excel','*.xlsx')]);
        if not p:return
        sheet=simpledialog.askstring('Excel','Tên sheet');group=simpledialog.askstring('Excel','Tiêu đề cột nhóm');metric=simpledialog.askstring('Excel','Tiêu đề cột số liệu')
        if not all((sheet,group,metric)):return
        self.summary=aggregate_survey(p,sheet,group,metric);self.invalidate();self.show(self.source_preview,self.summary)
    def generate(self):
        self.require_case();self.draft=create_draft({k:v.get() for k,v in self.meta.items()},self.rows,self.ws,self.asof.get(),self.summary);self.show(self.preview,'\n\n'.join(self.draft['body'])+'\n\n--- CẢNH BÁO ---\n'+'\n'.join(self.draft['warnings']));self.status.set('Đã sinh bản nháp từ dữ liệu đã xác nhận hoặc trường còn thiếu.')
    def export(self):
        self.require_case();
        if self.draft is None:self.generate()
        if not self.rows or check_matrix(self.rows,self.ws,self.asof.get()) or self.ws.regenerate_check(self.case):raise ValueError('Ma trận hoặc nguồn thay đổi/chưa đủ xác nhận; chỉ xuất bản nháp sau khi đối chiếu')
        p=self.ws.root/'cases'/self.case/'05-exports'/('draft-'+uuid.uuid4().hex[:10]);p.mkdir();export_docx(self.draft,p/'draft.docx');export_matrix(self.rows,p/'matrix.xlsx');data={'case':self.case,'source_ids':self.source_ids,**self.draft};(p/'case.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');(p/'validation.json').write_text(json.dumps(validate_docx(p/'draft.docx'),ensure_ascii=False,indent=2),encoding='utf-8');self.status.set('Đã lưu bộ hồ sơ DỰ THẢO: '+str(p))
    def save_matrix(self):
        p=filedialog.asksaveasfilename(defaultextension='.xlsx',filetypes=[('Excel','*.xlsx')]);
        if p:export_matrix(self.rows,p);self.status.set('Đã lưu ma trận đối chiếu')
    def check_word(self):
        p=filedialog.askopenfilename(filetypes=[('Word','*.docx')]);
        if p:self.show(self.preview,validate_docx(p))
    def template(self):
        p=filedialog.askopenfilename(filetypes=[('Word','*.docx')]);
        if not p:return
        id=simpledialog.askstring('Mẫu','Mã mẫu (ASCII)');
        if id and messagebox.askyesno('Xác nhận','Mẫu được phép dùng và đã duyệt?'):self.ws.update_template(id,p,self.who(),True);self.show(self.kpreview,self.ws.get('template',id))
    def fill(self):
        id=simpledialog.askstring('Mẫu','Mã mẫu đã lưu');
        if not id:return
        t=self.ws.get('template',id);f={}
        for key in t['profile']['fields']:
            val=simpledialog.askstring('Điền mẫu',key);f[key]=val or MISSING
        p=filedialog.asksaveasfilename(defaultextension='.docx',filetypes=[('Word','*.docx')]);
        if p:self.ws.fill_template(id,f,p);self.show(self.kpreview,validate_docx(p))
    def learn(self):
        a=filedialog.askopenfilename(title='Chọn bản trước chỉnh sửa',filetypes=[('Tài liệu','*.txt *.docx *.pdf')]);
        if not a:return
        b=filedialog.askopenfilename(title='Chọn bản đã duyệt',filetypes=[('Tài liệu','*.txt *.docx *.pdf')]);
        if not b:return
        rule=simpledialog.askstring('Quy tắc','Quy tắc văn phong đã xác nhận (không lưu số liệu cũ làm dữ kiện)')
        if not rule or not messagebox.askyesno('Xác nhận','Bản sau đã được duyệt và đồng ý lưu tri thức cục bộ?'):return
        txt=lambda p:'\n'.join(x['text'] for x in read_document(p)['segments']);self.ws.learn('L'+uuid.uuid4().hex[:12],self.meta['kind'].get(),txt(a),txt(b),rule,self.who(),True,True);self.knowledge()
    def org(self):
        p=filedialog.askopenfilename(filetypes=[('JSON','*.json')]);
        if p:self.ws.org_config('ORG',json.loads(Path(p).read_text(encoding='utf-8')),self.who());self.knowledge()
    def recipients(self):self.show(self.kpreview,self.ws.suggest_recipients('ORG',self.meta['relation'].get()))
    def knowledge(self):self.show(self.kpreview,{k:[{a:b for a,b in x.items() if a not in ('before','after')} for x in self.ws.latest(k)] for k in ('template','lesson','org')})
    def run_ai(self,fn,target):
        if self.busy:raise ValueError('AI đang chạy')
        if not messagebox.askyesno('AI cục bộ','Chỉ kết nối Ollama loopback. Xác nhận đã tắt cloud và tài liệu được phép xử lý?'):return
        rev=self.revision;self.busy=True;self.status.set('Đang gọi mô hình cục bộ; không tự tải mô hình.')
        def work():
            try:self.events.put((rev,target,fn(),None))
            except Exception as e:self.events.put((rev,target,None,str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            rev,target,v,e=self.events.get_nowait();self.busy=False
            if rev!=self.revision:self.status.set('Dữ liệu thay đổi; bỏ đề xuất AI cũ.')
            elif e:self.status.set('AI chưa khả dụng: '+e)
            else:
                if target is self.preview:self.ai_proposal=v
                self.show(target,v);self.status.set('Đề xuất AI chưa duyệt, không tự áp dụng vào ma trận hoặc bản nháp.')
        except queue.Empty:pass
        self.root.after(100,self.poll)
    def ai_reason(self):
        refs=self.incoming_refs();ai=LocalAI(self.model.get());ls=self.ws.lessons(self.meta['kind'].get(),' '.join(x['quote'] for x in refs));self.run_ai(lambda:ai.reason(refs,ls),self.source_preview)
    def ai_compose(self):
        self.generate();draft=self.draft;ai=LocalAI(self.model.get());ls=self.ws.lessons(self.meta['kind'].get(),self.meta['subject'].get());self.run_ai(lambda:ai.compose(draft,ls),self.preview)
    def apply_ai(self):
        if self.draft is None or self.ai_proposal is None:raise ValueError('Chưa có đề xuất AI đúng phiên bản')
        if not messagebox.askyesno('Xác nhận','Đã đọc và đối chiếu từng đoạn AI với ma trận? Áp dụng vào bản nháp, không phát hành.'):return
        self.draft=apply_ai_proposal(self.draft,self.ai_proposal,self.who(),True);self.show(self.preview,'\n\n'.join(self.draft['body'])+'\n\n--- CẢNH BÁO ---\n'+'\n'.join(self.draft['warnings']));self.ai_proposal=None
    def close(self):self.ws.close();self.root.destroy()
if __name__=='__main__':
    root=tk.Tk();App(root);root.mainloop()
