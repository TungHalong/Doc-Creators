"""V0.8 desktop: case RAG, linked dossiers, review and local backup."""
import json,os,tkinter as tk
from pathlib import Path
from tkinter import ttk,messagebox,simpledialog,filedialog
from app_v07 import AppV07
from core import LocalAI
from semantic import LocalEmbedding
from secure_v08 import LocalWorkspace,audit_workspace,encrypt_backup,restore_backup,check_import
from suite_v08 import (rag_search,verify_citation,propose_graph,propose_rules,graph_view,save_graph,get_graph,
                       revoke_graph,bundle_candidates,prepare_bundle,export_bundle,verify_bundle,propose_revision)

class AppV08(AppV07):
    workspace_factory=LocalWorkspace
    def __init__(self,root,workspace=None):
        super().__init__(root,workspace or Path.home()/'.doc-creators-v08');root.title('DOC CREATORS AI | V0.8 Integration')
        self.rag_tab=ttk.Frame(self.tabs,padding=8);self.tabs.add(self.rag_tab,text='09  RAG căn cứ')
        bar=ttk.Frame(self.rag_tab);bar.pack(fill='x');self.rag_query=tk.StringVar();ttk.Entry(bar,textvariable=self.rag_query,width=46).pack(side='left',fill='x',expand=True)
        self.btn(bar,'Tìm BM25',self.find_rag);self.btn(bar,'Tìm kết hợp AI',self.find_hybrid)
        ttk.Label(self.rag_tab,text='Chỉ truy hồi nguồn đã ghim trong hồ sơ. Trùng đoạn nguồn không chứng minh căn cứ có thể áp dụng.').pack(anchor='w')
        self.rag_results=self.textbox(self.rag_tab,32);self.rag_results.pack(fill='both',expand=True)
        self.bundle_tab=ttk.Frame(self.tabs,padding=8);self.tabs.add(self.bundle_tab,text='10  Bộ hồ sơ liên kết')
        b=ttk.Frame(self.bundle_tab);b.pack(fill='x');self.bundle_id=tk.StringVar(value='BUNDLE001');ttk.Label(b,text='Mã bộ kỹ năng').pack(side='left');ttk.Entry(b,textvariable=self.bundle_id,width=18).pack(side='left')
        for title,fn in [('Đề xuất từ mẫu',self.bundle_propose),('Mở phiên bản',self.bundle_open),('Kiểm tra đồ thị',self.bundle_view),('Duyệt + test',self.bundle_save),('Học lại mẫu',self.bundle_revision),('Thu hồi',self.bundle_revoke)]:self.btn(b,title,fn)
        b2=ttk.Frame(self.bundle_tab);b2.pack(fill='x')
        for title,fn in [('Gợi ý dữ liệu',self.bundle_suggest),('Điền ứng viên duy nhất',self.bundle_fill),('Kiểm tra bộ hồ sơ',self.bundle_check),('Xuất trọn bộ',self.bundle_export)]:self.btn(b2,title,fn)
        ttk.Label(self.bundle_tab,text='Chọn kỹ năng đã duyệt; quy tắc, liên kết và phép thử phải xác nhận. Chưa tự phát hành. Cấu hình nâng cao ở dạng JSON.',wraplength=1100).pack(anchor='w')
        pan=ttk.Panedwindow(self.bundle_tab,orient='horizontal');pan.pack(fill='both',expand=True);left=ttk.Frame(pan);right=ttk.Frame(pan);pan.add(left,weight=1);pan.add(right,weight=1)
        ttk.Label(left,text='Cấu hình đồ thị + ca kiểm thử độc lập').pack(anchor='w');self.graph_text=self.textbox(left,25);self.graph_text.pack(fill='both',expand=True)
        ttk.Label(right,text='Dữ liệu đã đối chiếu: value, evidence, reason').pack(anchor='w');self.bundle_values=self.textbox(right,14);self.bundle_values.pack(fill='both',expand=True)
        ttk.Label(right,text='Kết quả đối chiếu, gợi ý và đường dẫn đầu ra').pack(anchor='w');self.bundle_results=self.textbox(right,14);self.bundle_results.pack(fill='both',expand=True)
        self.graph_version=None;self.graph_loaded_id=None;self.candidate_cache=None
        self.security_tab=ttk.Frame(self.tabs,padding=8);self.tabs.add(self.security_tab,text='11  Kiểm tra & sao lưu')
        s=ttk.Frame(self.security_tab);s.pack(fill='x')
        for title,fn in [('Kiểm tra kho',self.audit),('Kiểm tra bộ hồ sơ',self.verify_export),('Sao lưu mã hóa',self.backup),('Khôi phục sang thư mục mới',self.restore),('Kiểm tra AI cục bộ',self.model_check)]:self.btn(s,title,fn)
        ttk.Label(self.security_tab,text='Sao lưu AES-GCM, thư mục riêng. Kho đang hoạt động chưa mã hóa; không dùng tài liệu mật. Khôi phục không ghi đè dữ liệu.',wraplength=1120).pack(anchor='w')
        self.sec_results=self.textbox(self.security_tab,28);self.sec_results.pack(fill='both',expand=True)
    def search(self):
        self.require_case();self.hits=rag_search(self.ws,self.case,self.asof.get(),self.query.get(),limit=30);self.hit_list.delete(0,'end')
        for r in self.hits:self.hit_list.insert('end',f"{r['id']} v{r['version']} {r['locator']} | {r['quote'][:160]}")
    def confirm_task(self):
        self.require_case();sel=self.task_list.selection()
        if not sel:raise ValueError('Chọn một yêu cầu')
        row=next(x for x in self.rows if x['task_id']==sel[0]);refs=[row['source'],*self.selected_evidence]
        if not all(verify_citation(self.ws,self.case,self.asof.get(),r)['verified'] for r in refs):raise ValueError('Căn cứ không khớp phạm vi hồ sơ')
        super().confirm_task()
    def export(self):
        if self.reviewed_plan() is None:raise ValueError('V0.8 yêu cầu đối chiếu đa nguồn (tab 08) trước khi xuất từ ma trận')
        super().export()
    def import_skill(self):
        # Inherited stage already runs protected_package; extra preflight before Office parsing.
        p=filedialog.askopenfilename(filetypes=[('Mẫu','*.docx *.xlsx *.pdf *.txt')]);
        if not p:return
        check_import(p)
        if not messagebox.askyesno('Xác nhận','Mẫu được phép lưu? Phiên bản mới sẽ vô hiệu hóa pin cũ.'):return
        from skill_factory import stage
        stage(self.ws,self.skill_id.get(),p,self.who(),permitted=True);self.show_skill()
    def find_rag(self):
        self.require_case();self.show(self.rag_results,rag_search(self.ws,self.case,self.asof.get(),self.rag_query.get()))
    def find_hybrid(self):
        self.require_case();path=self.ws.root;case=self.case;as_of=self.asof.get();q=self.rag_query.get()
        def work():
            ws=LocalWorkspace(path)
            try:return rag_search(ws,case,as_of,q,embedding=LocalEmbedding())
            finally:ws.close()
        self.run_ai(work,self.rag_results)
    def bundle_propose(self):
        ids=[s['id'] for s in self.ws.latest('skill') if s['status']=='active' and s['profile']['format'] in ('.docx','.xlsx')]
        if not ids:raise ValueError('Nhập và duyệt mẫu ở tab 07 trước')
        text=simpledialog.askstring('Kỹ năng','Chọn các mã, phân cách dấu phẩy:\n'+', '.join(ids),initialvalue=', '.join(ids[:6]));
        if not text:return
        g=propose_graph(self.ws,[x.strip() for x in text.split(',') if x.strip()]);self.show(self.graph_text,{'graph':g,'tests':[]});self.show(self.bundle_results,{'suggested_rules':propose_rules(g),'graph':graph_view(g),'note':'Chỉ đề xuất, tự đối chiếu và thêm phép thử kỳ vọng vào tests.'});self.graph_version=None;self.graph_loaded_id=self.bundle_id.get();self.candidate_cache=None
    def config(self):
        cfg=json.loads(self.value(self.graph_text));
        if set(cfg)!={'graph','tests'}:raise ValueError('Cần graph và tests')
        return cfg
    def bundle_open(self):
        s=self.ws.get('bundle','B_'+self.bundle_id.get());self.graph_version=s['version'];self.graph_loaded_id=self.bundle_id.get();self.show(self.graph_text,{'graph':s['graph'],'tests':s['tests']});self.show(self.bundle_results,{'version':s['version'],'status':s['status'],'changes':s['changes']});self.candidate_cache=None
    def bundle_view(self):
        from suite_v08 import graph_contract
        g=self.config()['graph'];graph_contract(self.ws,g);self.show(self.bundle_results,{'graph':graph_view(g),'suggested_rules':propose_rules(g)})
    def bundle_save(self):
        cfg=self.config();id=self.bundle_id.get()
        if self.graph_loaded_id!=id:raise ValueError('Mở đúng mã bộ kỹ năng')
        if not messagebox.askyesno('Duyệt liên kết','Đã xác nhận trường cùng nghĩa, công thức, điều kiện, phạm vi và các ca thử giả lập độc lập?'):return
        r=save_graph(self.ws,id,cfg['graph'],cfg['tests'],self.who(),approved=True,expected_version=self.graph_version);self.graph_version=r['version'];self.candidate_cache=None;self.show(self.bundle_results,r)
    def bundle_revision(self):
        id=self.bundle_id.get();p=propose_revision(self.ws,id);self.graph_version=p['previous']['version'];self.graph_loaded_id=id;self.candidate_cache=None;self.show(self.graph_text,{'graph':p['proposed_graph'],'tests':[]});self.show(self.bundle_results,p)
    def bundle_revoke(self):
        if not messagebox.askyesno('Thu hồi','Ngừng áp dụng đồ thị này cho hồ sơ mới?'):return
        revoke_graph(self.ws,self.bundle_id.get(),self.who(),confirmed=True);self.bundle_open()
    def bundle_suggest(self):
        self.require_case();p=bundle_candidates(self.ws,self.bundle_id.get(),self.case,self.asof.get());self.candidate_cache=p;self.show(self.bundle_results,p)
    def bundle_fill(self):
        self.require_case();fresh=bundle_candidates(self.ws,self.bundle_id.get(),self.case,self.asof.get())
        if self.candidate_cache!=fresh:raise ValueError('Tìm lại ứng viên đúng hồ sơ/phiên bản')
        if not messagebox.askyesno('Đối chiếu','Đã kiểm tra từng ứng viên duy nhất trong kết quả? Không tự chọn nguồn mâu thuẫn.'):return
        try:values=json.loads(self.value(self.bundle_values) or '{}')
        except ValueError:raise ValueError('Dữ liệu phải là JSON object')
        for k,x in fresh['fields'].items():
            if x['status']=='candidate' and not x['truncated']:
                m=x['matches'][0];values[k]={'value':m['value'],'evidence':m['evidence'],'reason':'Người dùng đã đối chiếu ứng viên duy nhất'}
        self.show(self.bundle_values,values)
    def bundle_check(self):
        self.require_case();self.show(self.bundle_results,prepare_bundle(self.ws,self.bundle_id.get(),self.case,self.asof.get(),json.loads(self.value(self.bundle_values)),self.rows))
    def bundle_export(self):
        self.require_case()
        if not messagebox.askyesno('Xuất bộ hồ sơ','Đã đối chiếu từng dữ liệu, quy tắc, thẩm quyền, mẫu và kết quả? Chỉ tạo bản nháp.'):return
        p=export_bundle(self.ws,self.bundle_id.get(),self.case,self.asof.get(),json.loads(self.value(self.bundle_values)),self.who(),confirmed=True,rows=self.rows);self.show(self.bundle_results,{'path':str(p),'verified_file_hashes':verify_bundle(p),'status':'DRAFT_ONLY'})
    def audit(self):self.show(self.sec_results,audit_workspace(self.ws))
    def verify_export(self):
        p=filedialog.askdirectory(title='Chọn thư mục bộ hồ sơ đã xuất')
        if p:self.show(self.sec_results,{'file_hashes_match':verify_bundle(p),'note':'Không phải chữ ký số hoặc thẩm định nghiệp vụ'})
    def backup(self):
        if self.busy:raise ValueError('Hoàn tất lượt AI trước khi sao lưu')
        p=filedialog.asksaveasfilename(defaultextension='.dcbackup');
        if not p:return
        a=simpledialog.askstring('Sao lưu','Mật khẩu tối thiểu 12 ký tự',show='*');b=simpledialog.askstring('Sao lưu','Nhập lại mật khẩu',show='*')
        if not a or a!=b:raise ValueError('Mật khẩu không khớp')
        self.show(self.sec_results,encrypt_backup(self.ws,p,a))
    def restore(self):
        p=filedialog.askopenfilename(filetypes=[('Sao lưu','.dcbackup')]);
        if not p:return
        dst=simpledialog.askstring('Khôi phục','Đường dẫn thư mục mới (không tồn tại)');pw=simpledialog.askstring('Khôi phục','Mật khẩu',show='*')
        if dst and pw:self.show(self.sec_results,{'restored':str(restore_backup(p,dst,pw)),'note':'Kho đang mở không thay đổi; mở kho mới bằng --workspace.'})
    def model_check(self):
        result={}
        for m in ('qwen3.5:2b','qwen3.5:4b','qwen3.5:9b','qwen3-embedding:0.6b'):
            try:result[m]={'installed':True,'details':LocalAI(m,timeout=3).check()}
            except Exception as e:result[m]={'installed':False,'reason':str(e)}
        self.show(self.sec_results,result)

def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--workspace');a=p.parse_args();os.umask(0o077);root=tk.Tk();AppV08(root,a.workspace);root.mainloop()
if __name__=='__main__':main()
