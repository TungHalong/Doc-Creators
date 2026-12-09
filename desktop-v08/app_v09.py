"""V0.9 administrative register tab. Uses V0.8 services and versioned record review."""
import argparse,json,os,tkinter as tk
from pathlib import Path
from tkinter import ttk,messagebox,simpledialog,filedialog
from app_v08 import AppV08
from register_v09 import (RegisterWorkspace,example_spec,save_register,get_register,register_rows,save_record,
    void_record,preview_xlsx,import_xlsx,period_report,publish_report,export_register,record_from_bundle,row_id,propose_register_from_skill,check_export_current)

class AppV09(AppV08):
    workspace_factory=RegisterWorkspace
    def __init__(self,root,workspace=None):
        super().__init__(root,workspace or Path.home()/'.doc-creators-v09')
        root.title('DOC CREATORS AI | V0.9 Register Link')
        self.register_tab=ttk.Frame(self.tabs,padding=8);self.tabs.add(self.register_tab,text='12  S\u1ed5 s\u00e1ch & th\u00f4ng tuy\u1ebfn')
        self.register_id=tk.StringVar(value='REG001');self.register_scope=tk.StringVar(value='DEMO');self.register_start=tk.StringVar(value=self.asof.get()[:7]+'-01');self.register_end=tk.StringVar(value=self.asof.get());self.register_version=0;self.register_loaded=None;self.row_version=0;self.row_loaded=None;self.report=None;self.import_preview=None;self.import_path=None
        bar=ttk.Frame(self.register_tab);bar.pack(fill='x')
        ttk.Label(bar,text='M\u00e3 s\u1ed5').pack(side='left');ttk.Entry(bar,textvariable=self.register_id,width=18).pack(side='left')
        for label,fn in [('M\u1eabu gi\u1ea3 l\u1eadp',self.reg_example),('M\u1eabu s\u1ed5 nghi\u1ec7p v\u1ee5',self.reg_catalog),('H\u1ecdc t\u1eeb m\u1eabu',self.reg_learn),('M\u1edf s\u1ed5',self.reg_open),('Duy\u1ec7t c\u1ea5u tr\u00fac',self.reg_save),('L\u00e0m m\u1edbi',self.reg_refresh)]:self.btn(bar,label,fn)
        bar2=ttk.Frame(self.register_tab);bar2.pack(fill='x')
        for label,fn in [('Th\u00eam d\u00f2ng',self.reg_new),('Nh\u1eadp form',self.reg_form),('M\u1edf d\u00f2ng',self.reg_load_row),('L\u01b0u d\u00f2ng',self.reg_write),('Thu h\u1ed3i d\u00f2ng',self.reg_void),('Xem tr\u01b0\u1edbc Excel',self.reg_import_preview),('Duy\u1ec7t nh\u1eadp Excel',self.reg_import_accept),('T\u1eeb b\u1ed9 h\u1ed3 s\u01a1',self.reg_from_bundle)]:self.btn(bar2,label,fn)
        ttk.Label(self.register_tab,text='M\u1ed7i d\u00f2ng c\u00f3 m\u00e3, ph\u1ea1m vi, ng\u00e0y, phi\u00ean b\u1ea3n. Ch\u1ec9 d\u00f9ng d\u1eef li\u1ec7u gi\u1ea3 l\u1eadp/c\u00f4ng khai. C\u1ea5u tr\u00fac v\u00e0 \u00e1nh x\u1ea1 c\u1ed9t n\u00e2ng cao d\u00f9ng JSON.').pack(anchor='w')
        self.reg_list=ttk.Treeview(self.register_tab,columns=('scope','date','version','state','values'),show='tree headings',height=7)
        for c,t,w in [('#0','M\u00e3 d\u00f2ng',150),('scope','Ph\u1ea1m vi',100),('date','Ng\u00e0y',100),('version','Phi\u00ean b\u1ea3n',75),('state','Tr\u1ea1ng th\u00e1i',85),('values','D\u1eef li\u1ec7u',540)]:self.reg_list.heading(c,text=t);self.reg_list.column(c,width=w)
        self.reg_list.pack(fill='x');self.reg_list.bind('<Double-1>',lambda e:self.guard(self.reg_load_row))
        pan=ttk.Panedwindow(self.register_tab,orient='horizontal');pan.pack(fill='both',expand=True);left=ttk.Frame(pan);right=ttk.Frame(pan);pan.add(left,weight=1);pan.add(right,weight=1)
        ttk.Label(left,text='C\u1ea5u tr\u00fac s\u1ed5 / quy t\u1eafc t\u1ed5ng h\u1ee3p').pack(anchor='w');self.reg_spec=self.textbox(left,15);self.reg_spec.pack(fill='both',expand=True)
        ttk.Label(right,text='D\u1eef li\u1ec7u d\u00f2ng (JSON)').pack(anchor='w');self.reg_row=self.textbox(right,9);self.reg_row.pack(fill='both',expand=True)
        ttk.Label(right,text='K\u1ebft qu\u1ea3 \u0111\u1ed1i chi\u1ebfu / xem tr\u01b0\u1edbc').pack(anchor='w');self.reg_result=self.textbox(right,9);self.reg_result.pack(fill='both',expand=True)
        b=ttk.Frame(self.register_tab);b.pack(fill='x')
        for title,var,width in [('Ph\u1ea1m vi',self.register_scope,16),('T\u1eeb ng\u00e0y',self.register_start,11),('\u0110\u1ebfn ng\u00e0y',self.register_end,11)]:ttk.Label(b,text=title).pack(side='left');ttk.Entry(b,textvariable=var,width=width).pack(side='left')
        for title,fn in [('T\u1ed5ng h\u1ee3p k\u1ef3',self.reg_report),('Xu\u1ea5t s\u1ed5 Excel',self.reg_export),('Ghim v\u00e0o h\u1ed3 s\u01a1',self.reg_publish)]:self.btn(b,title,fn)
        self.reg_example()
    def verify_export(self):
        p=filedialog.askdirectory(title='Choose exported dossier directory')
        if p:self.show(self.sec_results,check_export_current(self.ws,p))
    def reg_example(self):
        self.register_loaded=self.register_id.get();self.register_version=0;self.show(self.reg_spec,example_spec());self.reg_new();self.report=None;self.import_preview=None
    def reg_catalog(self):
        import sys
        base=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent));specs=json.loads((base/'register_examples_v09.json').read_text(encoding='utf-8'));id=simpledialog.askstring('Register examples','Choose: '+', '.join(specs))
        if not id:return
        if id not in specs:raise ValueError('Unknown example')
        self.register_loaded=self.register_id.get();self.register_version=0;self.show(self.reg_spec,specs[id]);self.show(self.reg_result,{'note':'Illustrative schema; verify field and metric meanings before approval','state_examples':['done','pending']});self.reg_new()
    def reg_learn(self):
        ids=[x['id'] for x in self.ws.latest('skill') if x['status']=='active']
        id=simpledialog.askstring('Skill','Approved skill ID: '+', '.join(ids))
        if not id:return
        p=propose_register_from_skill(self.ws,id);self.register_loaded=self.register_id.get();self.register_version=0;self.show(self.reg_spec,p['spec']);self.show(self.reg_result,p);self.reg_new()
    def reg_form(self):
        r=get_register(self.ws,self.register_id.get());d=self.row_input();win=tk.Toplevel(self.root);win.title('Register row editor');win.transient(self.root);frame=ttk.Frame(win,padding=10);frame.pack(fill='both',expand=True);v={}
        for i,(key,lab,typ,value) in enumerate([('record_id','Record ID','text',d['record_id']),('scope','Scope','text',d['scope']),('event_date','Date YYYY-MM-DD','date',d['event_date'])]+[(f['id'],f['label'],f['type'],d['values'].get(f['id'])) for f in r['spec']['fields']]+[('reason','Review reason','text',d['reason'])]):
            # Reserve form metadata names; field ids are validated by the register spec.
            v[key]=tk.StringVar(value='' if value is None else str(value).lower() if type(value) is bool else str(value));ttk.Label(frame,text=lab+' ('+typ+')').grid(row=i,column=0,sticky='w')
            widget=ttk.Combobox(frame,textvariable=v[key],values=['','true','false'],state='readonly') if typ=='boolean' else ttk.Entry(frame,textvariable=v[key],width=50)
            widget.grid(row=i,column=1,sticky='ew',padx=4,pady=2)
        def apply():
            values={}
            for f in r['spec']['fields']:
                raw=v[f['id']].get();values[f['id']]=None if raw=='' else raw=='true' if f['type']=='boolean' else raw
            self.show(self.reg_row,{'record_id':v['record_id'].get(),'scope':v['scope'].get(),'event_date':v['event_date'].get(),'values':values,'reason':v['reason'].get()});win.destroy()
        ttk.Button(frame,text='Apply to draft row (not saved)',command=apply).grid(row=len(v),column=1,sticky='e',pady=6)
        frame.columnconfigure(1,weight=1);win.grab_set()
    def reg_open(self):
        r=get_register(self.ws,self.register_id.get());self.register_loaded=r['id'];self.register_version=r['version'];self.show(self.reg_spec,r['spec']);self.reg_new();self.reg_refresh()
    def reg_save(self):
        if self.register_loaded!=self.register_id.get():raise ValueError('Open the correct register first')
        if not messagebox.askyesno('Review','Confirm field meanings, data types and aggregation rules?'):return
        r=save_register(self.ws,self.register_id.get(),json.loads(self.value(self.reg_spec)),self.who(),expected_version=self.register_version,confirmed=True);self.register_version=r['version'];self.reg_refresh();self.show(self.reg_result,r)
    def reg_refresh(self):
        r=get_register(self.ws,self.register_id.get());self.reg_list.delete(*self.reg_list.get_children())
        for x in register_rows(self.ws,r['id'],True):self.reg_list.insert('','end',iid=x['id'],text=x['record_id'],values=(x['scope'],x['event_date'],x['version'],x['status'],json.dumps(x['values'],ensure_ascii=False)))
    def reg_new(self):
        self.row_loaded=None;self.row_version=0
        try:fields=get_register(self.ws,self.register_id.get())['spec']['fields']
        except KeyError:fields=example_spec()['fields']
        self.show(self.reg_row,{'record_id':'','scope':self.register_scope.get(),'event_date':self.asof.get(),'values':{f['id']:None for f in fields},'reason':''})
    def reg_load_row(self):
        sel=self.reg_list.selection()
        if not sel:raise ValueError('Select a record')
        x=self.ws.get('register_row',sel[0]);self.row_loaded=(x['register'],x['record_id']);self.row_version=x['version'];self.show(self.reg_row,{k:x[k] for k in ('record_id','scope','event_date','values','reason')});self.show(self.reg_result,x)
    def row_input(self):
        d=json.loads(self.value(self.reg_row));key=(self.register_id.get(),d['record_id'])
        if self.row_loaded is not None and key!=self.row_loaded:raise ValueError('Use New row to change record identifier')
        return d
    def reg_write(self):
        d=self.row_input()
        if not messagebox.askyesno('Review','Confirm reviewed manual values? Correction creates a new version and removes old evidence binding.'):return
        r=save_record(self.ws,self.register_id.get(),d['record_id'],d['scope'],d['event_date'],d['values'],d['reason'],self.who(),expected_version=self.row_version,confirmed=True);self.row_loaded=(self.register_id.get(),d['record_id']);self.row_version=r['version'];self.reg_refresh();self.show(self.reg_result,r);self.invalidate()
    def reg_void(self):
        d=self.row_input()
        if self.row_loaded is None or not messagebox.askyesno('Void','Void the selected record while keeping its history?'):return
        r=void_record(self.ws,self.register_id.get(),d['record_id'],d['reason'],self.who(),expected_version=self.row_version,confirmed=True);self.reg_new();self.reg_refresh();self.show(self.reg_result,r);self.invalidate()
    def reg_import_preview(self):
        p=filedialog.askopenfilename(filetypes=[('Excel','*.xlsx')])
        if not p:return
        sh=simpledialog.askstring('Excel','Sheet name:')
        if not sh:return
        raw=simpledialog.askstring('Excel','Optional JSON: field id -> header (blank uses field ids)')
        if raw is None:return
        q=preview_xlsx(self.ws,self.register_id.get(),p,sh,json.loads(raw) if raw.strip() else None);self.import_preview=q;self.import_path=p;self.show(self.reg_result,q)
    def reg_import_accept(self):
        if self.import_preview is None:raise ValueError('Preview Excel before importing')
        reason=simpledialog.askstring('Review','Reason / review of all imported rows:')
        if not reason or not messagebox.askyesno('Review','Import every previewed row in one transaction?'):return
        out=import_xlsx(self.ws,self.register_id.get(),self.import_path,self.import_preview,reason,self.who(),confirmed=True);self.import_preview=None;self.reg_refresh();self.show(self.reg_result,{'imported':len(out),'versions':out});self.invalidate()
    def reg_from_bundle(self):
        self.require_case();d=self.row_input();raw=simpledialog.askstring('Mapping','JSON: register field id -> shared field ID or D1.field in tab 10')
        if not raw or not messagebox.askyesno('Review','Confirm source bundle and field mapping?'):return
        out=record_from_bundle(self.ws,self.register_id.get(),d['record_id'],d['scope'],d['event_date'],self.bundle_id.get(),self.case,self.asof.get(),json.loads(self.value(self.bundle_values)),self.rows,json.loads(raw),d['reason'],self.who(),expected_version=self.row_version,confirmed=True);self.row_loaded=(self.register_id.get(),d['record_id']);self.row_version=out['version'];self.reg_refresh();self.reg_list.selection_set(out['id']);self.reg_load_row();self.invalidate()
    def reg_report(self):
        args=(self.ws,self.register_id.get(),self.register_scope.get(),self.register_start.get(),self.register_end.get(),self.asof.get());p=period_report(*args)
        if p['state']!='ready' and messagebox.askyesno('Empty period','Confirm no records in this exact scope and period?'):p=period_report(*args,confirm_empty=True)
        self.report=p;self.show(self.reg_result,p)
    def reg_report_current(self):
        p=self.report
        if p is None or (p['register']['id'],p['scope'],p['start'],p['end'],p['as_of'])!=(self.register_id.get(),self.register_scope.get(),self.register_start.get(),self.register_end.get(),self.asof.get()):raise ValueError('Recalculate current period first')
        return p
    def reg_export(self):
        p=self.reg_report_current();out=filedialog.asksaveasfilename(defaultextension='.xlsx',filetypes=[('Excel','*.xlsx')]);
        if out:self.show(self.reg_result,{'path':str(export_register(self.ws,p,out)),'report':p})
    def reg_publish(self):
        self.require_case();p=self.reg_report_current()
        if not messagebox.askyesno('Review','Pin this reviewed period summary to the current case? Existing matrix review must be redone.'):return
        r=publish_report(self.ws,self.case,p,self.who(),confirmed=True);self.source_ids=[x['id'] for x in self.ws.get('case',self.case)['sources']];self.invalidate();self.refresh();self.show(self.reg_result,r)

def main():
    p=argparse.ArgumentParser();p.add_argument('--workspace');a=p.parse_args();os.umask(0o077);root=tk.Tk();AppV09(root,a.workspace);root.mainloop()
if __name__=='__main__':main()
