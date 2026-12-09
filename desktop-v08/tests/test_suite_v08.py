import copy,json,tempfile,unittest,zipfile,os
from pathlib import Path
from unittest.mock import patch
from docx import Document
from openpyxl import load_workbook
from core import Workspace,confirm_row
from skill_factory import stage,activate,revoke
from secure_v08 import LocalWorkspace,audit_workspace,encrypt_backup,restore_backup,check_import
from suite_v08 import (rag_search,verify_citation,propose_graph,propose_rules,graph_view,graph_contract,calculate,
    save_graph,get_graph,revoke_graph,prepare_bundle,bundle_candidates,export_bundle,verify_bundle,propose_revision,propose_negative_tests,schema)
from demo_v08 import demo
from format_v08 import layout,compare_layout
DATE='2026-12-09'; WHO='Synthetic reviewer'; PW='Test-passphrase-123456'

class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name);self.w=LocalWorkspace(self.p/'ws');self.case,_=self.w.create_case('Synthetic',WHO)
        self.add('A','Yêu cầu báo cáo kết quả khảo sát.','incoming');self.add('B','Số phiếu: 12\nThời hạn báo cáo: 10/12/2026','facts');self.add('R','Báo cáo phải đối chiếu nguồn.','reference');self.add('X','Báo cáo khảo sát của hồ sơ khác.','reference');self.w.snapshot(self.case,['A','B','R'],WHO)
    def tearDown(self):self.w.close();self.tmp.cleanup()
    def add(self,id,text,role,**kw):
        p=self.p/(id+'.txt');p.write_text(text,encoding='utf-8');self.w.import_source(p,id,WHO,role=role,approved=True,**kw)
    def search(self,q='báo cáo',**kw):return rag_search(self.w,self.case,DATE,q,**kw)
    def test_case_scope(self):self.assertEqual({r['id'] for r in self.search()},{'A','B','R'})
    def test_reference_only(self):self.assertEqual({r['id'] for r in self.search(roles=['reference'])},{'R'})
    def test_no_match(self):self.assertEqual(self.search('xylophone'),[])
    def test_empty(self):self.assertEqual(self.search(''),[])
    def test_limit(self):self.assertEqual(len(self.search(limit=1)),1)
    def test_limit_invalid(self):
        with self.assertRaises(ValueError):self.search(limit=100)
    def test_citation_valid(self):self.assertTrue(verify_citation(self.w,self.case,DATE,self.search()[0])['verified'])
    def test_citation_wrong_quote(self):
        r=self.search()[0];r['quote']='Not in source';self.assertFalse(verify_citation(self.w,self.case,DATE,r)['verified'])
    def test_citation_wrong_number(self):
        r=self.search()[0];r['document_number']='Fake';self.assertFalse(verify_citation(self.w,self.case,DATE,r)['verified'])
    def test_cross_case_citation(self):
        r=self.w.source_refs(['X'],DATE)[0];self.assertFalse(verify_citation(self.w,self.case,DATE,r)['verified'])
    def test_changed_source(self):
        self.add('A','Yêu cầu khác','incoming')
        with self.assertRaises(ValueError):self.search()
    def test_tampered_file(self):
        (self.w.root/self.w.get('source','A')['object']).write_text('tamper')
        with self.assertRaises(ValueError):self.search()
    def test_expired(self):
        self.add('E','Báo cáo đã hết hiệu lực','reference',effective_to='2026-01-01');self.w.snapshot(self.case,['E'],WHO)
        with self.assertRaises(ValueError):self.search()
    def test_hybrid_rejects_foreign(self):
        class E:
            def retrieve(self,*a,**kw):return [{'id':'X','version':1,'locator':'L1','quote':'Báo cáo khảo sát của hồ sơ khác.'}]
        with self.assertRaises(ValueError):self.search(embedding=E())
    def test_hybrid_anchored(self):
        class E:
            def retrieve(self,q,refs,limit):return list(reversed(refs))
        self.assertTrue(all(x['retrieval']=='hybrid_shortlist' for x in self.search(embedding=E())))
    def test_legacy_scope(self):self.assertNotIn('X',{r['id'] for r in self.w.search('báo cáo',DATE,source_ids=['A','B','R'])})

class GraphTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name);self.w=LocalWorkspace(self.p/'ws');self.case,_=self.w.create_case('Synthetic',WHO)
        for id,title in [('A','BÁO CÁO'),('B','TỜ TRÌNH')]:self.add_skill(id,title)
        self.g=propose_graph(self.w,['A','B']);self.k=next(iter(self.g['shared']));self.val={self.k:'Synthetic topic'};self.tests=[{'values':self.val,'expected':self.val}]
    def tearDown(self):self.w.close();self.tmp.cleanup()
    def add_skill(self,id,title,extra=False):
        p=self.p/(id+'.docx');d=Document();d.add_heading(title,0);d.add_paragraph('Chủ đề: {{topic}}');
        if extra:d.add_paragraph('Ghi chú: {{note}}')
        d.save(p);v=stage(self.w,id,p,WHO,permitted=True);activate(self.w,id,v['version'],WHO,'report' if title=='BÁO CÁO' else 'submission',approved=True,clean_template=True)
    def save(self):return save_graph(self.w,'G',self.g,self.tests,WHO,approved=True)
    def add_fact(self,id,text):
        p=self.p/(id+'.txt');p.write_text(text,encoding='utf-8');self.w.import_source(p,id,WHO,role='facts',approved=True)
    def inputs(self):return {self.k:{'value':'Synthetic topic','reason':'Manually reviewed synthetic input'}}
    def test_shared_field(self):self.assertEqual(len(self.g['shared']),1)
    def test_graph_view(self):self.assertEqual(len(graph_view(self.g)['edges']),2)
    def test_calculate(self):self.assertEqual(calculate(self.w,self.g,self.val)['inputs']['D2']['topic'],'Synthetic topic')
    def test_missing_required(self):
        with self.assertRaises(ValueError):calculate(self.w,self.g,{})
    def test_unknown_field(self):
        with self.assertRaises(ValueError):calculate(self.w,self.g,{**self.val,'extra':1})
    def test_missing_binding(self):
        del self.g['bindings']['D2.topic']
        with self.assertRaises(ValueError):graph_contract(self.w,self.g)
    def test_cross_type(self):
        self.g['shared'][self.k]['type']='integer'
        with self.assertRaises(ValueError):graph_contract(self.w,self.g)
    def test_linked_document(self):
        self.g['bindings']['D2.topic']={'node':'D1','field':'topic'};self.assertEqual(calculate(self.w,self.g,self.val)['inputs']['D2']['topic'],'Synthetic topic')
    def test_cycle(self):
        self.g['bindings']={'D1.topic':{'node':'D2','field':'topic'},'D2.topic':{'node':'D1','field':'topic'}}
        with self.assertRaises(ValueError):graph_contract(self.w,self.g)
    def test_arithmetic(self):
        for k in ('a','b','c'):self.g['shared'][k]=schema(k,'integer',k)
        self.g['rules']=[{'op':'sub','target':'c','args':['a','b']}];self.assertEqual(calculate(self.w,self.g,{**self.val,'a':7,'b':3})['shared']['c'],'4')
    def test_divide_zero(self):
        for k in ('a','b','c'):self.g['shared'][k]=schema(k,'decimal',k)
        self.g['rules']=[{'op':'div','target':'c','args':['a','b']}]
        with self.assertRaises(ValueError):calculate(self.w,self.g,{**self.val,'a':7,'b':0})
    def test_derived_override(self):
        for k in ('a','b','c'):self.g['shared'][k]=schema(k,'integer',k)
        self.g['rules']=[{'op':'add','target':'c','args':['a','b']}]
        with self.assertRaises(ValueError):calculate(self.w,self.g,{**self.val,'a':1,'b':2,'c':3})
    def test_rule_cycle(self):
        for k in ('a','b','c'):self.g['shared'][k]=schema(k,'integer',k)
        self.g['rules']=[{'op':'add','target':'a','args':['b','c']},{'op':'add','target':'b','args':['a','c']}]
        with self.assertRaises(ValueError):graph_contract(self.w,self.g)
    def test_reject_executable_rule(self):
        self.g['rules']=[{'op':'eval','args':[self.k,self.k]}]
        with self.assertRaises(ValueError):graph_contract(self.w,self.g)
    def test_approval(self):
        with self.assertRaises(ValueError):save_graph(self.w,'G',self.g,self.tests,WHO)
    def test_tests_required(self):
        with self.assertRaises(ValueError):save_graph(self.w,'G',self.g,[],WHO,approved=True)
    def test_wrong_expected(self):
        self.tests[0]['expected']={self.k:'Wrong'}
        with self.assertRaises(ValueError):self.save()
    def test_link_expectation_required(self):
        self.g['bindings']['D2.topic']={'node':'D1','field':'topic'}
        with self.assertRaises(ValueError):self.save()
    def test_version_history(self):
        v=self.save();v2=save_graph(self.w,'G',self.g,self.tests,WHO,approved=True,expected_version=v['version']);self.assertEqual(v2['version'],2)
    def test_stale_version_guard(self):
        self.save()
        with self.assertRaises(ValueError):self.save()
    def test_revocation(self):
        self.save();revoke_graph(self.w,'G',WHO,confirmed=True)
        with self.assertRaises(ValueError):get_graph(self.w,'G')
    def test_skill_update_blocks(self):
        self.save();self.add_skill('A','BÁO CÁO',True)
        with self.assertRaises(ValueError):get_graph(self.w,'G')
    def test_revision_learning(self):
        self.save();self.add_skill('A','BÁO CÁO',True);r=propose_revision(self.w,'G');self.assertIn('D1.note',r['changes']['bindings']['added']);self.assertTrue(r['review_reuse_candidates']);self.assertEqual(self.w.get('bundle','B_G')['version'],1)
    def test_auto_negative_tests(self):
        cases=propose_negative_tests(self.w,self.g,self.val);self.assertGreaterEqual(len(cases),2);save_graph(self.w,'G',self.g,self.tests+cases,WHO,approved=True)
    def test_manual_provenance(self):
        self.save();r=prepare_bundle(self.w,'G',self.case,DATE,self.inputs());self.assertEqual(r['provenance'][self.k]['status'],'manual_reviewed_not_source_verified')
    def test_unique_candidate(self):
        self.save();self.add_fact('F','topic: Synthetic topic');self.w.snapshot(self.case,['F'],WHO);c=bundle_candidates(self.w,'G',self.case,DATE)['fields'][self.k];self.assertEqual(c['status'],'candidate');m=c['matches'][0];e={self.k:{**m,'reason':'Reviewed source'}};self.assertEqual(prepare_bundle(self.w,'G',self.case,DATE,e)['provenance'][self.k]['status'],'source_linked')
    def test_existing_evidence_no_manual_override(self):
        self.save();self.add_fact('F','topic: Other value');self.w.snapshot(self.case,['F'],WHO)
        with self.assertRaises(ValueError):prepare_bundle(self.w,'G',self.case,DATE,self.inputs())
    def test_conflict_requires_selected_source(self):
        self.save();self.add_fact('F','topic: Synthetic topic');self.add_fact('H','topic: Different');self.w.snapshot(self.case,['F','H'],WHO);c=bundle_candidates(self.w,'G',self.case,DATE)['fields'][self.k];self.assertEqual(c['status'],'conflict');e={self.k:{**c['matches'][0],'reason':'Reviewed conflict'}};self.assertEqual(prepare_bundle(self.w,'G',self.case,DATE,e)['provenance'][self.k]['status'],'source_linked_conflict_reviewed')
    def test_wrong_evidence_value(self):
        self.save();self.add_fact('F','topic: Synthetic topic');self.w.snapshot(self.case,['F'],WHO);c=bundle_candidates(self.w,'G',self.case,DATE)['fields'][self.k];e={self.k:{**c['matches'][0],'value':'Wrong','reason':'Wrong'}}
        with self.assertRaises(ValueError):prepare_bundle(self.w,'G',self.case,DATE,e)
    def test_package_hash(self):
        self.save();p=export_bundle(self.w,'G',self.case,DATE,self.inputs(),WHO,confirmed=True);self.assertTrue(verify_bundle(p));next(p.rglob('draft.docx')).write_bytes(b'bad');self.assertFalse(verify_bundle(p))
    def test_extra_file_invalidates(self):
        self.save();p=export_bundle(self.w,'G',self.case,DATE,self.inputs(),WHO,confirmed=True);(p/'extra.txt').write_text('extra');self.assertFalse(verify_bundle(p))
    def test_rule_proposals(self):
        g=copy.deepcopy(self.g)
        for k,l in [('a','Số lượng tiếp nhận'),('b','Số lượng đã giải quyết'),('c','Số lượng còn lại')]:g['shared'][k]=schema(k,'integer',l)
        self.assertEqual({x['rule']['op'] for x in propose_rules(g)},{'le','sub'});self.assertEqual(g['rules'],[])
    def test_comparison_guard(self):
        self.g['shared'].update(a=schema('a','integer','a'),b=schema('b','integer','b'))
        self.g['rules']=[{'op':'le','args':['a','b']}]
        with self.assertRaises(ValueError):calculate(self.w,self.g,{**self.val,'a':6,'b':3})
    def test_derived_conflict_blocks(self):
        for k,l in [('a','Số lượng tiếp nhận'),('b','Số lượng đã giải quyết'),('c','Số lượng còn lại')]:self.g['shared'][k]=schema(k,'integer',l)
        self.g['rules']=[{'op':'sub','target':'c','args':['a','b']}]
        self.tests=[{'values':{**self.val,'a':10,'b':3},'expected':{'c':'7'}}];self.save();self.add_fact('F','Số lượng tiếp nhận: 10\nSố lượng đã giải quyết: 3\nSố lượng còn lại: 99');self.w.snapshot(self.case,['F'],WHO)
        c=bundle_candidates(self.w,'G',self.case,DATE)['fields'];e=self.inputs()
        for k in ('a','b'):e[k]={**c[k]['matches'][0],'reason':'Synthetic reviewed'}
        with self.assertRaisesRegex(ValueError,'Calculated value conflicts'):prepare_bundle(self.w,'G',self.case,DATE,e)
    def test_numeric_canonical_candidates(self):
        self.g['shared']['a']=schema('a','decimal','amount');self.tests=[{'values':{**self.val,'a':10},'expected':{'a':'10'}}];self.save();self.add_fact('F','amount: 10.0');self.add_fact('H','amount: 10');self.w.snapshot(self.case,['F','H'],WHO)
        self.assertEqual(bundle_candidates(self.w,'G',self.case,DATE)['fields']['a']['status'],'candidate')
    def test_no_issue(self):
        self.save()
        with self.assertRaises(ValueError):export_bundle(self.w,'G',self.case,DATE,self.inputs(),WHO)
    def test_format_comparison(self):
        self.save();p=export_bundle(self.w,'G',self.case,DATE,self.inputs(),WHO,confirmed=True);reports=list(p.rglob('layout-check.json'));self.assertEqual(len(reports),2);self.assertTrue(all(json.loads(x.read_text())['same_supported_layout'] for x in reports))
    def test_atomic_failure(self):
        self.save();parent=self.w.root/'cases'/self.case/'05-exports'
        with patch('suite_v08.generate',side_effect=ValueError('synthetic failed')):
            with self.assertRaises(ValueError):export_bundle(self.w,'G',self.case,DATE,self.inputs(),WHO,confirmed=True)
        self.assertFalse(list(parent.iterdir()))

class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name);self.w=LocalWorkspace(self.p/'ws');self.case,_=self.w.create_case('Synthetic',WHO);p=self.p/'src.txt';p.write_text('Synthetic data');self.w.import_source(p,'F',WHO,approved=True,role='facts');self.w.snapshot(self.case,['F'],WHO)
    def tearDown(self):self.w.close();self.tmp.cleanup()
    def backup(self):p=self.p/'backup.dcbackup';encrypt_backup(self.w,p,PW);return p
    def test_audit(self):self.assertTrue(audit_workspace(self.w)['ok'])
    def test_audit_tamper(self):
        (self.w.root/self.w.get('source','F')['object']).write_bytes(b'x');self.assertFalse(audit_workspace(self.w)['ok'])
    def test_backup_restore(self):
        p=self.backup();dst=restore_backup(p,self.p/'restore',PW);w=LocalWorkspace(dst)
        try:self.assertEqual(w.get('case',self.case)['digest'],self.w.get('case',self.case)['digest']);self.assertTrue(audit_workspace(w)['ok']);self.assertTrue((w.root/'cases'/self.case/'05-exports').is_dir())
        finally:w.close()
    def test_backup_wrong_pass(self):
        p=self.backup()
        with self.assertRaises(ValueError):restore_backup(p,self.p/'restore','Wrong-passphrase-123')
        self.assertFalse((self.p/'restore').exists())
    def test_backup_tamper(self):
        p=self.backup();b=bytearray(p.read_bytes());b[-1]^=1;p.write_bytes(b)
        with self.assertRaises(ValueError):restore_backup(p,self.p/'restore',PW)
    def test_backup_no_overwrite(self):
        p=self.backup()
        with self.assertRaises(ValueError):encrypt_backup(self.w,p,PW)
    def test_restore_no_overwrite(self):
        p=self.backup()
        with self.assertRaises(ValueError):restore_backup(p,self.w.root,PW)
    def test_backup_short_password(self):
        with self.assertRaises(ValueError):encrypt_backup(self.w,self.p/'x','short')
    def test_private_workspace(self):
        if os.name=='posix':self.assertEqual(self.w.root.stat().st_mode&0o077,0)
    def test_broad_permissions(self):
        if os.name=='posix':
            p=self.p/'broad';p.mkdir(mode=0o755);p.chmod(0o755)
            with self.assertRaises(ValueError):LocalWorkspace(p)
    def test_symlink_workspace(self):
        link=self.p/'link';link.symlink_to(self.w.root,target_is_directory=True)
        with self.assertRaises(ValueError):LocalWorkspace(link)
    def test_reject_traversal_package(self):
        p=self.p/'bad.docx'
        with zipfile.ZipFile(p,'w') as z:z.writestr('../bad','x')
        with self.assertRaises(ValueError):check_import(p)
    def test_reject_macro(self):
        p=self.p/'bad.docx'
        with zipfile.ZipFile(p,'w') as z:z.writestr('word/vbaProject.bin','x')
        with self.assertRaises(ValueError):check_import(p)

class FullDossierTests(unittest.TestCase):
    def test_seven_linked_documents(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);w=LocalWorkspace(p/'ws')
            try:
                r=demo(w,p/'templates');out=Path(r['bundle']);manifest=json.loads((out/'bundle.json').read_text());self.assertEqual(r['file_count'],7);self.assertTrue(verify_bundle(out));self.assertEqual(len(manifest['matrix']),2);self.assertEqual(len(r['graph']['rules']),3)
                report='\n'.join(x.text for x in Document(out/'D1_report'/'draft.docx').paragraphs);plan='\n'.join(x.text for x in Document(out/'D3_plan'/'draft.docx').paragraphs);self.assertIn('12 phiếu',report);self.assertNotIn('Đề xuất nội dung phổ biến',report);self.assertIn('Đề xuất nội dung phổ biến',plan)
                wb=load_workbook(out/'D7_form'/'draft.xlsx');self.assertEqual(wb['Form']['B4'].value,12);wb.close();self.assertTrue(all(json.loads(x.read_text())['same_supported_layout'] for x in out.rglob('layout-check.json')))
            finally:w.close()

if __name__=='__main__':unittest.main()
