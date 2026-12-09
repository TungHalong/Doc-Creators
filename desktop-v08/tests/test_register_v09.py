import copy,json,tempfile,unittest
from pathlib import Path
from openpyxl import Workbook,load_workbook
from docx import Document
from register_v09 import *
from suite_v08 import bundle_candidates,propose_graph,save_graph,export_bundle,verify_bundle,rag_search
from skill_factory import stage,activate
from secure_v08 import audit_workspace,encrypt_backup,restore_backup
D='2026-12-09';WHO='Synthetic reviewer';START='2026-12-01';END='2026-12-09';SCOPE='SYNTHETIC A'
class RegisterTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name);self.w=RegisterWorkspace(self.p/'ws');self.case,_=self.w.create_case('Synthetic',WHO);self.spec=example_spec();self.save()
    def tearDown(self):self.w.close();self.tmp.cleanup()
    def save(self,**kw):return save_register(self.w,'REG',self.spec,WHO,confirmed=True,**kw)
    def record(self,key='R1',scope=SCOPE,day=D,received=10,resolved=8,state='done',**kw):return save_record(self.w,'REG',key,scope,day,{'subject':'Synthetic','received':received,'resolved':resolved,'state':state},'Reviewed synthetic',WHO,confirmed=True,**kw)
    def report(self,**kw):return period_report(self.w,'REG',SCOPE,START,END,D,**kw)
    def pub(self,r=None,case=None):return publish_report(self.w,case or self.case,r or self.report(),WHO,confirmed=True)
    def workbook(self,rows=None):
        p=self.p/'import.xlsx';b=Workbook();s=b.active;s.title='Data';s.append(['record_id','scope','event_date','subject','received','resolved','state']);
        for r in (rows if rows is not None else [['X1',SCOPE,D,'Synthetic',7,5,'done'],['X2',SCOPE,D,'Synthetic',3,1,'pending']]):s.append(r)
        b.save(p);b.close();return p
    def graph(self,label='Total received',id='GRAPH'):
        p=self.p/(id+'.docx');d=Document();d.add_heading('REPORT (SYNTHETIC)',0);d.add_paragraph(label+':');d.save(p);v=stage(self.w,id,p,WHO,permitted=True);s=self.w.get('skill',id);f=s['profile']['fields'][0];activate(self.w,id,v['version'],WHO,'report',overrides={f['id']:{'type':'integer','nonnegative':True}},approved=True,clean_template=True);g=propose_graph(self.w,[id]);k=next(iter(g['shared']));save_graph(self.w,id,g,[{'values':{k:12},'expected':{k:'12'}}],WHO,approved=True);return k
    def test_schema_version(self):self.assertEqual(get_register(self.w,'REG')['version'],1)
    def test_review_required(self):
        with self.assertRaises(ValueError):save_register(self.w,'NEW',self.spec,WHO)
    def test_duplicate_schema(self):
        self.spec['fields'].append(self.spec['fields'][0]);
        with self.assertRaises(ValueError):self.save(expected_version=1)
    def test_bad_metric(self):
        self.spec['metrics'][1]['field']='subject'
        with self.assertRaises(ValueError):self.save(expected_version=1)
    def test_schema_migration_blocked(self):
        self.record();self.spec['fields'].append(schema('extra','text','Extra'))
        with self.assertRaises(ValueError):self.save(expected_version=1)
    def test_stale_schema_edit(self):
        self.save(expected_version=1)
        with self.assertRaises(ValueError):self.save(expected_version=1)
    def test_manual_review_required(self):
        with self.assertRaises(ValueError):save_record(self.w,'REG','R',SCOPE,D,{},'review',WHO)
    def test_record_correction_history(self):
        a=self.record();b=self.record(received=11,expected_version=1);self.assertEqual(b['version'],2);self.assertEqual(self.w.get('register_row',a['id'],1)['values']['received'],'10');self.assertEqual(self.report()['metrics']['Total received'],'11')
    def test_stale_edit(self):
        self.record();self.record(received=11,expected_version=1)
        with self.assertRaises(ValueError):self.record(expected_version=1)
    def test_duplicate_record(self):
        self.record()
        with self.assertRaises(ValueError):self.record()
    def test_invalid_date(self):
        with self.assertRaises(ValueError):self.record(day='2026-02-30')
    def test_negative_count(self):
        with self.assertRaises(ValueError):self.record(received=-1)
    def test_fractional_count(self):
        with self.assertRaises(ValueError):self.record(received=1.5)
    def test_scope_period(self):
        self.record();self.record('R2',received=2,state='pending');self.record('R3',scope='SYNTHETIC B',received=99);self.record('R4',day='2026-11-30',received=99);self.record('R5',day='2026-12-10',received=99)
        self.assertEqual(self.report()['metrics'],{'Number of records':2,'Total received':'12','Total resolved':'16','Completed records':1})
    def test_empty_requires_confirmation(self):
        r=self.report();self.assertEqual(r['state'],'empty_requires_confirmation')
        with self.assertRaises(ValueError):self.pub(r)
        x=self.pub(self.report(confirm_empty=True));self.assertTrue(self.w.source_ok(self.w.get('source',x['source']['id']),D))
    def test_invalid_period(self):
        with self.assertRaises(ValueError):period_report(self.w,'REG',SCOPE,D,START,D)
    def test_future_end(self):
        with self.assertRaises(ValueError):period_report(self.w,'REG',SCOPE,START,'2026-12-31',D)
    def test_missing_sum_not_zero(self):
        self.spec['fields'][1]['required']=False;self.save(expected_version=1);self.record(received=None)
        with self.assertRaises(ValueError):self.report()
    def test_void_history(self):
        a=self.record();void_record(self.w,'REG','R1','Void reviewed',WHO,expected_version=1,confirmed=True);self.assertEqual(self.report()['state'],'empty_requires_confirmation');self.assertEqual(self.w.get('register_row',a['id'],1)['status'],'active')
        with self.assertRaises(ValueError):self.record(expected_version=2)
    def test_import_preview(self):
        p=self.workbook();a=preview_xlsx(self.w,'REG',p,'Data');self.assertEqual(len(a['rows']),2);self.assertEqual(register_rows(self.w,'REG'),[]);self.assertEqual(a['rows'][0]['origin']['row'],2)
    def test_import_commit_and_trace(self):
        p=self.workbook();a=preview_xlsx(self.w,'REG',p,'Data');self.assertEqual(len(import_xlsx(self.w,'REG',p,a,'Reviewed Excel',WHO,confirmed=True)),2);self.assertEqual(self.report()['metrics']['Total received'],'10');row=register_rows(self.w,'REG')[0];self.assertEqual(row['origin']['sheet'],'Data');self.assertTrue((self.w.root/row['origin']['object']).is_file())
    def test_import_changed(self):
        p=self.workbook();a=preview_xlsx(self.w,'REG',p,'Data');self.workbook([['X1',SCOPE,D,'Synthetic',9,5,'done']]);
        with self.assertRaises(ValueError):import_xlsx(self.w,'REG',p,a,'review',WHO,confirmed=True)
        self.assertEqual(register_rows(self.w,'REG'),[])
    def test_import_duplicate(self):
        p=self.workbook([['X1',SCOPE,D,'Synthetic',1,1,'done'],['X1',SCOPE,D,'Synthetic',1,1,'done']]);
        with self.assertRaises(ValueError):preview_xlsx(self.w,'REG',p,'Data')
    def test_import_formula(self):
        p=self.workbook([['X1',SCOPE,D,'Synthetic','=1+2',1,'done']]);
        with self.assertRaises(ValueError):preview_xlsx(self.w,'REG',p,'Data')
    def test_import_rollback(self):
        p=self.workbook();a=preview_xlsx(self.w,'REG',p,'Data');
        from unittest.mock import patch
        import register_v09 as m
        original=m._save_row;n=[0]
        def fail(*args,**kw):
            n[0]+=1
            if n[0]==2:raise ValueError('Synthetic failure')
            return original(*args,**kw)
        with patch('register_v09._save_row',side_effect=fail):
            with self.assertRaises(ValueError):import_xlsx(self.w,'REG',p,a,'Review',WHO,confirmed=True)
        self.assertEqual(register_rows(self.w,'REG'),[])
    def test_import_object_modified(self):
        p=self.workbook();a=preview_xlsx(self.w,'REG',p,'Data');import_xlsx(self.w,'REG',p,a,'Review',WHO,confirmed=True);(self.w.root/a['rows'][0]['origin']['object']).write_text('tamper')
        with self.assertRaises(ValueError):self.report()
    def test_publish_stale_preview(self):
        self.record();a=self.report();self.record('R2')
        with self.assertRaises(ValueError):self.pub(a)
    def test_publish_new_source(self):
        self.record();p=self.pub();s=self.w.get('source',p['source']['id']);self.assertTrue(self.w.source_ok(s,D));self.assertEqual(self.w.regenerate_check(self.case),[]);self.assertTrue(any(x['quote']=='Total received: 10' for x in rag_search(self.w,self.case,D,'Total received')))
    def test_late_record_invalidates(self):
        self.record();p=self.pub();self.record('R2');self.assertIn(p['source']['id'],self.w.regenerate_check(self.case))
        with self.assertRaises(ValueError):rag_search(self.w,self.case,D,'Total received')
    def test_correction_invalidates_even_same_total(self):
        self.record();p=self.pub();self.record(expected_version=1);self.assertIn(p['source']['id'],self.w.regenerate_check(self.case))
    def test_void_invalidates(self):
        self.record();p=self.pub();void_record(self.w,'REG','R1','Void',WHO,expected_version=1,confirmed=True);self.assertIn(p['source']['id'],self.w.regenerate_check(self.case))
    def test_other_scope_not_stale(self):
        self.record();self.pub();self.record('R2',scope='OTHER');self.assertEqual(self.w.regenerate_check(self.case),[])
    def test_other_period_not_stale(self):
        self.record();self.pub();self.record('R2',day='2026-11-30');self.assertEqual(self.w.regenerate_check(self.case),[])
    def test_republish_updates_only_derived_pin(self):
        self.record();a=self.pub();self.record('R2');b=self.pub();self.assertEqual(a['source']['id'],b['source']['id']);self.assertEqual(b['source']['version'],2);self.assertEqual(self.w.regenerate_check(self.case),[])
    def test_wrong_case_rejected(self):
        self.record();a=self.pub();c,_=self.w.create_case('Other',WHO);self.w.snapshot(c,[a['source']['id']],WHO)
        with self.assertRaises(ValueError):rag_search(self.w,c,D,'Total received')
    def test_export_xlsx(self):
        self.record();p=export_register(self.w,self.report(),self.p/'out.xlsx');w=load_workbook(p);self.assertEqual(w.sheetnames,['Summary','Register','Trace']);self.assertEqual(w['Register']['A2'].value,'R1');self.assertEqual(w['Summary']['B8'].value,'10');w.close()
    def test_export_no_formula_injection(self):
        save_record(self.w,'REG','=2+2',SCOPE,D,{'subject':'=1+2','received':10,'resolved':1,'state':'done'},'Review',WHO,confirmed=True);p=export_register(self.w,self.report(),self.p/'out.xlsx');w=load_workbook(p);self.assertEqual(w['Register']['A2'].data_type,'s');self.assertEqual(w['Register']['F2'].data_type,'s');w.close()
    def test_export_stale(self):
        self.record();p=self.report();self.record('R2');
        with self.assertRaises(ValueError):export_register(self.w,p,self.p/'out.xlsx')
    def test_export_no_overwrite(self):
        self.record();p=self.p/'out.xlsx';p.write_text('existing');
        with self.assertRaises(ValueError):export_register(self.w,self.report(),p)
        self.assertEqual(p.read_text(),'existing')
    def test_backup_and_restore(self):
        self.record();self.pub();p=self.p/'copy.dcbackup';encrypt_backup(self.w,p,'Synthetic-pass-123');dest=self.p/'restored';restore_backup(p,dest,'Synthetic-pass-123');w=RegisterWorkspace(dest)
        try:self.assertTrue(audit_workspace(w)['ok']);self.assertEqual(w.regenerate_check(self.case),[]);self.assertEqual(period_report(w,'REG',SCOPE,START,END,D)['metrics']['Total received'],'10')
        finally:w.close()
    def test_bundle_output_and_stale_gate(self):
        k=self.graph();self.record();self.pub();c=bundle_candidates(self.w,'GRAPH',self.case,D)['fields'][k];self.assertEqual(c['status'],'candidate');m=c['matches'][0];entries={k:{'value':m['value'],'evidence':m['evidence'],'reason':'Reviewed ledger'}};out=export_bundle(self.w,'GRAPH',self.case,D,entries,WHO,confirmed=True);self.assertTrue(verify_bundle(out));d=Document(next(out.rglob('draft.docx')));self.assertTrue(any('Total received: 10' in x.text for x in d.paragraphs));self.record('R2')
        with self.assertRaises(ValueError):export_bundle(self.w,'GRAPH',self.case,D,entries,WHO,confirmed=True)
    def test_bundle_to_register(self):
        k=self.graph();entries={k:{'value':12,'reason':'Reviewed synthetic manual'}};s={'title':'Simple','fields':[schema('amount','integer','Amount',True,True)],'metrics':[{'label':'Amount sum','op':'sum','field':'amount'}]};save_register(self.w,'SIMPLE',s,WHO,confirmed=True);r=record_from_bundle(self.w,'SIMPLE','R',SCOPE,D,'GRAPH',self.case,D,entries,[],{'amount':k},'Review mapping',WHO,confirmed=True);self.assertEqual(self.w.get('register_row',r['id'])['values']['amount'],'12');self.assertEqual(period_report(self.w,'SIMPLE',SCOPE,START,END,D)['metrics']['Amount sum'],'12')
    def test_cycle_rejected(self):
        k=self.graph();self.record();self.pub();
        with self.assertRaises(ValueError):record_from_bundle(self.w,'REG','R2',SCOPE,D,'GRAPH',self.case,D,{},[],{'received':k},'Review',WHO,confirmed=True)
    def test_propose_from_skill(self):
        self.graph();p=propose_register_from_skill(self.w,'GRAPH');self.assertEqual(p['status'],'proposal_only');self.assertEqual(p['spec']['metrics'],[{'label':'Number of records','op':'count'}]);self.assertEqual(len(p['suggested_metrics']),1);self.assertEqual(p['suggested_metrics'][0]['op'],'sum')
    def test_import_header_labels(self):
        p=self.workbook();w=load_workbook(p);s=w['Data'];s['D1']='Subject';s['E1']='Received';s['F1']='Resolved';s['G1']='State';w.save(p);w.close();self.assertEqual(len(preview_xlsx(self.w,'REG',p,'Data')['rows']),2)
    def test_import_audit_tamper(self):
        p=self.workbook();q=preview_xlsx(self.w,'REG',p,'Data');import_xlsx(self.w,'REG',p,q,'Review',WHO,confirmed=True);(self.w.root/q['rows'][0]['origin']['object']).write_text('tamper');self.assertFalse(audit_workspace(self.w)['ok'])
    def test_derived_id_reserved(self):
        self.record();x=self.pub();p=self.p/'f.txt';p.write_text('Fake: 0')
        with self.assertRaises(ValueError):self.w.import_source(p,x['source']['id'],WHO,approved=True,role='facts')
    def test_bundle_output_mapping(self):
        k=self.graph();g=get_graph(self.w,'GRAPH')['graph'];dest=next(iter(g['bindings']));entries={k:{'value':12,'reason':'Reviewed synthetic manual'}};s={'title':'Simple','fields':[schema('amount','integer','Amount',True,True)],'metrics':[{'label':'Amount sum','op':'sum','field':'amount'}]};save_register(self.w,'SIMPLE',s,WHO,confirmed=True);r=record_from_bundle(self.w,'SIMPLE','R',SCOPE,D,'GRAPH',self.case,D,entries,[],{'amount':dest},'Review mapping',WHO,confirmed=True);self.assertEqual(self.w.get('register_row',r['id'])['values']['amount'],'12')
    def test_numeric_export(self):
        self.record();p=export_register(self.w,self.report(),self.p/'out.xlsx');w=load_workbook(p);self.assertEqual(w['Register']['G2'].value,10);self.assertEqual(w['Register']['G2'].data_type,'n');self.assertEqual(json.loads(w['Trace']['E2'].value)['received'],'10');w.close()
    def test_graph_change_invalidates_origin(self):
        k=self.graph();entries={k:{'value':12,'reason':'Reviewed synthetic manual'}};s={'title':'Simple','fields':[schema('amount','integer','Amount',True,True)],'metrics':[{'label':'Amount sum','op':'sum','field':'amount'}]};save_register(self.w,'SIMPLE',s,WHO,confirmed=True);record_from_bundle(self.w,'SIMPLE','R',SCOPE,D,'GRAPH',self.case,D,entries,[],{'amount':k},'Review mapping',WHO,confirmed=True);g=get_graph(self.w,'GRAPH');save_graph(self.w,'GRAPH',g['graph'],g['tests'],WHO,approved=True,expected_version=g['version'])
        with self.assertRaises(ValueError):period_report(self.w,'SIMPLE',SCOPE,START,END,D)
    def test_legacy_workspace_rejects_derived_source(self):
        self.record();r=self.pub();w=LocalWorkspace(self.w.root)
        try:
            self.assertFalse(w.source_ok(w.get('source',r['source']['id']),D))
            with self.assertRaises(ValueError):rag_search(w,self.case,D,'Total received')
        finally:w.close()
    def test_export_current_vs_hash(self):
        k=self.graph();self.record();self.pub();m=bundle_candidates(self.w,'GRAPH',self.case,D)['fields'][k]['matches'][0];entries={k:{'value':m['value'],'evidence':m['evidence'],'reason':'Review'}};out=export_bundle(self.w,'GRAPH',self.case,D,entries,WHO,confirmed=True);self.assertEqual(check_export_current(self.w,out)['status'],'current_draft_only');self.record('R2');a=check_export_current(self.w,out);self.assertTrue(a['file_hashes_match']);self.assertFalse(a['sources_current'])
    def test_changed_source_from_bundle(self):
        k=self.graph();p=self.p/'f.txt';p.write_text('Total received: 12');self.w.import_source(p,'F',WHO,approved=True,role='facts');self.w.snapshot(self.case,['F'],WHO);m=bundle_candidates(self.w,'GRAPH',self.case,D)['fields'][k]['matches'][0];entries={k:{'value':m['value'],'evidence':m['evidence'],'reason':'Review'}};s={'title':'Simple','fields':[schema('amount','integer','Amount',True,True)],'metrics':[{'label':'Amount sum','op':'sum','field':'amount'}]};save_register(self.w,'SIMPLE',s,WHO,confirmed=True);record_from_bundle(self.w,'SIMPLE','R',SCOPE,D,'GRAPH',self.case,D,entries,[],{'amount':k},'Review mapping',WHO,confirmed=True);p.write_text('Total received: 13');self.w.import_source(p,'F',WHO,approved=True,role='facts')
        with self.assertRaises(ValueError):period_report(self.w,'SIMPLE',SCOPE,START,END,D)
    def test_catalog_all_examples(self):
        specs=json.loads((Path(__file__).resolve().parents[1]/'register_examples_v09.json').read_text(encoding='utf-8'));self.assertEqual(len(specs),6);self.assertTrue(all(register_spec(x)==x for x in specs.values()))
