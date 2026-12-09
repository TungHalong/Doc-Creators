import json, tempfile, unittest, zipfile
from pathlib import Path
from decimal import Decimal
from docx import Document
from openpyxl import Workbook, load_workbook
from core import Workspace, hash_bytes
from skill_factory import (discover, stage, activate, compute, run_checks, generate, suggest, revoke,
                           parse_formula, evaluate, dependencies, model_context, verify_context,
                           compare_profiles, KINDS, inferred_type, propose_values, accept_candidates)

class Skills(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name);self.ws=Workspace(self.p/'ws')
    def tearDown(self):self.ws.close();self.tmp.cleanup()
    def doc(self,title='BÁO CÁO',extra=False):
        p=self.p/'template.docx';d=Document();d.add_paragraph(title);d.add_heading('I. Kết quả',1);r=d.add_paragraph('Tên: ');r.add_run('{{na').bold=True;r.add_run('me}}');d.add_paragraph('Họ tên: {{name}}');d.add_paragraph('Số lượng: ....');t=d.add_table(rows=1,cols=2);t.cell(0,0).text='Ngày bắt đầu';
        if extra:d.add_paragraph('{{extra}}')
        d.save(p);return p
    def sheet(self,formula='=SUM(B2:B3)',extra=None):
        p=self.p/'template.xlsx';w=Workbook();s=w.active;s.title='Form';s.append(['BIỂU MẪU']);s.append(['Số lượng A:','{{count_a}}']);s.append(['Số lượng B:','{{count_b}}']);s.append(['Tổng',formula]);
        if extra:s.append(['Tiếp',extra])
        w.save(p);w.close();return p
    def stage(self,p,id='S'):return stage(self.ws,id,p,'reviewer',permitted=True)
    def activate(self,id='S',kind='report',overrides=None,tests=()):return activate(self.ws,id,self.ws.get('skill',id)['version'],'reviewer',kind,overrides,tests,approved=True,clean_template=True)
    def values(self):
        p=self.ws.get('skill','S')['profile'];return {f['id']:{'text':'Mẫu thử','integer':8,'date':'2026-12-07','decimal':3.5,'boolean':True}[f['type']] for f in p['fields']}
    def example(self,expected=7):return [{'id':'independent_sum','values':{'count_a':3,'count_b':4},'expect':'pass','calculated':{'Form!B4':expected}}]
    def test_01_report_title(self):self.assertEqual(discover(self.doc())['kind'],'report')
    def test_02_title_kinds(self):
        for title,k in [('TỜ TRÌNH','submission'),('KẾ HOẠCH','plan'),('QUYẾT ĐỊNH','decision'),('BIỂU MẪU','form'),('GIÁO ÁN','lesson'),('BIÊN BẢN','minutes')]:
            with self.subTest(title=title):self.assertEqual(discover(self.doc(title))['kind'],k)
    def test_03_repeated_field(self):
        f=discover(self.doc())['fields'][0];self.assertEqual(f['id'],'name');self.assertEqual(len(f['locations']),2)
    def test_04_blank_field(self):self.assertTrue(any(f['type']=='integer' for f in discover(self.doc())['fields']))
    def test_05_table_blank(self):self.assertTrue(any(f['type']=='date' and f['locations'][0]['mode']=='blank_cell' for f in discover(self.doc())['fields']))
    def test_06_heading(self):self.assertIn('Kết quả',discover(self.doc())['headings'][0]['title'])
    def test_07_staging_consent(self):
        with self.assertRaises(ValueError):stage(self.ws,'S',self.doc(),'reviewer')
    def test_08_pending_block(self):
        self.stage(self.doc());self.assertEqual(self.ws.get('skill','S')['status'],'pending')
        with self.assertRaises(ValueError):generate(self.ws,'S',1,{},self.p/'out','reviewer',confirmed=True)
    def test_09_approve_clean(self):
        self.stage(self.doc())
        with self.assertRaises(ValueError):activate(self.ws,'S',1,'reviewer','report',approved=True)
    def test_10_activate(self):
        self.stage(self.doc());self.activate();s=self.ws.get('skill','S');self.assertEqual(s['status'],'active');self.assertTrue(all(x['passed'] for x in s['tests']))
    def test_11_missing_field(self):
        self.stage(self.doc());self.activate();v=self.values();v.pop('name')
        with self.assertRaises(ValueError):compute(self.ws.get('skill','S')['profile'],v)
    def test_12_invalid_date(self):
        p=discover(self.doc());v={f['id']:('2026-02-30' if f['type']=='date' else 2 if f['type']=='integer' else 'A') for f in p['fields']}
        with self.assertRaises(ValueError):compute(p,v)
    def test_13_negative_count(self):
        self.stage(self.doc());self.activate();p=self.ws.get('skill','S')['profile'];v=self.values();v[next(f['id'] for f in p['fields'] if f['type']=='integer')]=-3
        with self.assertRaises(ValueError):compute(p,v)
    def test_14_unknown_field(self):
        self.stage(self.doc());self.activate()
        with self.assertRaises(ValueError):compute(self.ws.get('skill','S')['profile'],{**self.values(),'typo':'x'})
    def test_15_docx_generation(self):
        original=self.doc();h=hash_bytes(original.read_bytes());self.stage(original);self.activate();p=generate(self.ws,'S',2,self.values(),self.p/'out','reviewer',confirmed=True);d=Document(p/'draft.docx');text='\n'.join(x.text for x in d.paragraphs);self.assertIn('DỰ THẢO',text);self.assertIn('Tên: Mẫu thử',text);self.assertIn('Họ tên: Mẫu thử',text);self.assertIn('Số lượng: 8',text);self.assertEqual(d.tables[0].cell(0,1).text,'2026-12-07');self.assertEqual(h,hash_bytes(original.read_bytes()));self.assertEqual(json.loads((p/'manifest.json').read_text())['status'],'DRAFT_ONLY')
    def test_16_optional(self):
        self.stage(self.doc());self.activate(overrides={'name':{'required':False}});v=self.values();v.pop('name');compute(self.ws.get('skill','S')['profile'],v)
    def test_17_ignore_inferred(self):
        self.stage(self.doc());p=self.ws.get('skill','S')['profile'];f=next(f for f in p['fields'] if f['type']=='date');self.activate(overrides={f['id']:{'ignore':True}});self.assertNotIn(f['id'],self.values())
    def test_18_ignore_explicit_block(self):
        self.stage(self.doc())
        with self.assertRaises(ValueError):self.activate(overrides={'name':{'ignore':True}})
    def test_19_update_stales_active(self):
        self.stage(self.doc());self.activate();self.stage(self.doc(extra=True));s=self.ws.get('skill','S');self.assertIn('extra',s['changes']['added_fields']);self.assertEqual(s['status'],'pending')
        with self.assertRaises(ValueError):generate(self.ws,'S',2,{},self.p,'reviewer',confirmed=True)
    def test_20_revoke(self):
        self.stage(self.doc());self.activate();revoke(self.ws,'S','reviewer',approved=True);self.assertFalse(suggest(self.ws,'report'));self.assertEqual(self.ws.get('skill','S',2)['status'],'active')
    def test_21_approved_context(self):
        self.stage(self.doc());self.activate();r,m=model_context(self.ws,'S','report');self.assertIn('name',r[0]['rule']);self.assertNotIn('Họ tên:',r[0]['rule']);self.assertTrue(verify_context(self.ws,m))
    def test_22_context_scope(self):
        self.stage(self.doc());self.activate()
        with self.assertRaises(ValueError):model_context(self.ws,'S','plan')
    def test_23_context_stale(self):
        self.stage(self.doc());self.activate();_,m=model_context(self.ws,'S','report');self.activate(overrides={'name':{'required':False}})
        with self.assertRaises(ValueError):verify_context(self.ws,m)
    def test_24_original_tamper(self):
        self.stage(self.doc());self.activate();s=self.ws.get('skill','S');(self.ws.root/s['object']).write_bytes(b'x')
        with self.assertRaises(ValueError):generate(self.ws,'S',2,self.values(),self.p,'reviewer',confirmed=True)
    def test_25_formula(self):self.assertEqual(discover(self.sheet())['rules'][0]['dependencies'],['Form!B2','Form!B3'])
    def test_26_formula_test_required(self):
        self.stage(self.sheet())
        with self.assertRaises(ValueError):self.activate(kind='form')
    def test_27_formula_correct(self):
        self.stage(self.sheet());self.activate(kind='form',tests=self.example());p=self.ws.get('skill','S')['profile'];_,r=compute(p,{'count_a':3,'count_b':4});self.assertEqual(r['Form!B4'],Decimal(7))
    def test_28_formula_wrong_expected(self):
        self.stage(self.sheet())
        with self.assertRaises(ValueError):self.activate(kind='form',tests=self.example(8))
    def test_29_xlsx_snapshot(self):
        self.stage(self.sheet());self.activate(kind='form',tests=self.example());p=generate(self.ws,'S',2,{'count_a':5,'count_b':9},self.p/'out','reviewer',confirmed=True);w=load_workbook(p/'draft.xlsx');self.assertEqual(w['Form']['B4'].value,14);self.assertEqual(w['Form']['B4'].data_type,'n');self.assertIn('DRAFT_REVIEW',w.sheetnames);w.close()
    def test_30_formula_external(self):
        for x in ['=WEBSERVICE("https://example.com")','=Sheet2!B2','=B2^2','=INDIRECT("B2")','=B2**2']:
            with self.subTest(x=x),self.assertRaises(ValueError):parse_formula(x,'S')
    def test_31_formula_cycle(self):
        self.stage(self.sheet('=B5','=B4'))
        with self.assertRaises(ValueError):self.activate(kind='form',tests=self.example())
    def test_32_formula_missing_reference(self):
        self.stage(self.sheet('=B2+C3'))
        with self.assertRaises(ValueError):self.activate(kind='form',tests=self.example())
    def test_33_formula_divzero(self):
        with self.assertRaises(ValueError):evaluate(parse_formula('=B2/B3','S'),lambda _:0)
    def test_34_formula_arithmetic(self):self.assertEqual(evaluate(parse_formula('=(B2+B3)*2-1','S'),lambda _:3),Decimal(11))
    def test_35_formula_chain(self):
        self.stage(self.sheet('=B2+B3','=B4*2'));self.activate(kind='form',tests=[{'id':'chain','values':{'count_a':3,'count_b':4},'expect':'pass','calculated':{'Form!B4':7,'Form!B5':14}}]);_,r=compute(self.ws.get('skill','S')['profile'],{'count_a':2,'count_b':3});self.assertEqual(r['Form!B5'],10)
    def test_36_formula_optional_block(self):
        self.stage(self.sheet())
        with self.assertRaises(ValueError):self.activate(kind='form',overrides={'count_a':{'required':False}},tests=self.example())
    def test_37_formula_type_block(self):
        self.stage(self.sheet())
        with self.assertRaises(ValueError):self.activate(kind='form',overrides={'count_a':{'type':'text','nonnegative':False}},tests=self.example())
    def test_38_nonformula_xlsx_text(self):
        p=self.p/'text.xlsx';w=Workbook();w.active['A1']='{{name}}';w.save(p);w.close();self.stage(p);self.activate(kind='form');out=generate(self.ws,'S',2,{'name':'=1+2'},self.p/'out','reviewer',confirmed=True);w=load_workbook(out/'draft.xlsx');self.assertEqual(w['Sheet']['A1'].data_type,'s');w.close()
    def test_39_txt_reference_only(self):
        p=self.p/'form.txt';p.write_text('BIỂU MẪU\nTên: ...',encoding='utf-8');self.stage(p);self.activate(kind='form');
        with self.assertRaises(ValueError):generate(self.ws,'S',2,self.values(),self.p,'reviewer',confirmed=True)
    def test_40_no_fields(self):
        p=self.p/'sample.txt';p.write_text('BÁO CÁO\nĐã xong 23 việc.',encoding='utf-8');self.stage(p)
        with self.assertRaises(ValueError):self.activate()
    def test_41_bad_placeholder(self):
        p=self.p/'bad.docx';d=Document();d.add_paragraph('{{tên}}');d.save(p);self.stage(p)
        with self.assertRaises(ValueError):self.activate()
    def test_42_label_only_excel(self):
        p=self.p/'label.xlsx';w=Workbook();w.active['A1']='Số lượng:';w.save(p);w.close();self.assertEqual(discover(p)['fields'][0]['locations'][0]['locator'],'Sheet!B1')
    def test_43_no_fixed_values_as_inputs(self):
        p=self.sheet();w=load_workbook(p);w.active['B3']=42;w.save(p);w.close();self.stage(p)
        with self.assertRaises(ValueError):self.activate(kind='form',tests=self.example())
    def test_44_no_unconfirmed_generation(self):
        self.stage(self.doc());self.activate()
        with self.assertRaises(ValueError):generate(self.ws,'S',2,self.values(),self.p,'reviewer')
    def test_45_scope_suggest(self):
        self.stage(self.doc());self.activate();self.assertEqual(len(suggest(self.ws,'report')),1);self.assertEqual(suggest(self.ws,'decision'),[])
    def test_46_profile_history_persists(self):
        self.stage(self.doc());self.activate();self.ws.close();self.ws=Workspace(self.p/'ws');self.assertEqual(self.ws.get('skill','S')['version'],2)
    def test_47_external_relationship(self):
        p=self.sheet();w=load_workbook(p);w.active['A1'].hyperlink='https://example.com';w.save(p);w.close()
        with self.assertRaises(ValueError):discover(p)
    def test_48_formula_limit(self):
        with self.assertRaises(ValueError):parse_formula('=SUM(A1:A100000)','S')
    def test_49_no_auto_generalize_numbers(self):
        p=self.doc();d=Document(p);d.add_paragraph('Kết quả của ví dụ: 999.');d.save(p);self.stage(p);self.activate();rules,_=model_context(self.ws,'S','report');self.assertNotIn('999',rules[0]['rule'])
    def test_50_comparison(self):
        p=discover(self.doc());q=discover(self.doc(extra=True));self.assertEqual(compare_profiles(p,q)['added_fields'],['extra'])

    def test_51_date_order(self):
        p=self.p/'dates.docx';d=Document();d.add_paragraph('KẾ HOẠCH');d.add_paragraph('Ngày bắt đầu: ...');d.add_paragraph('Ngày kết thúc: ...');d.save(p);self.stage(p);self.activate(kind='plan');profile=self.ws.get('skill','S')['profile'];c=profile['constraints'][0]
        compute(profile,{c['start']:'2026-12-01',c['end']:'2026-12-02'})
        with self.assertRaises(ValueError):compute(profile,{c['start']:'2026-12-03',c['end']:'2026-12-02'})
    def test_52_candidate_current_case(self):
        self.stage(self.doc());self.activate();case,_=self.ws.create_case('Example','reviewer');p=self.p/'facts.txt';p.write_text('name: Mẫu mới\nSố lượng: 12\nNgày bắt đầu: 2026-12-01',encoding='utf-8');self.ws.import_source(p,'F','reviewer',approved=True,role='facts');self.ws.snapshot(case,['F'],'reviewer');r=propose_values(self.ws,'S',case,'2026-12-07');self.assertEqual(len(r['rows']),3);self.assertTrue(all(x['status']=='candidate' for x in r['rows']));self.assertTrue(all(x['candidates'][0]['evidence'] for x in r['rows']))
    def test_53_candidate_conflict(self):
        self.stage(self.doc());self.activate();case,_=self.ws.create_case('Example','reviewer');p=self.p/'facts.txt';p.write_text('name: Mẫu mới\nname: Mẫu khác',encoding='utf-8');self.ws.import_source(p,'F','reviewer',approved=True,role='facts');self.ws.snapshot(case,['F'],'reviewer');r=propose_values(self.ws,'S',case,'2026-12-07');self.assertEqual(r['rows'][0]['status'],'conflict')
    def test_54_candidate_no_other_case(self):
        self.stage(self.doc());self.activate();case,_=self.ws.create_case('Example','reviewer');p=self.p/'facts.txt';p.write_text('name: Không được dùng',encoding='utf-8');self.ws.import_source(p,'F','reviewer',approved=True,role='facts');r=propose_values(self.ws,'S',case,'2026-12-07');self.assertTrue(all(x['status']=='missing' for x in r['rows']))
    def test_55_candidate_xlsx(self):
        self.stage(self.doc());self.activate();case,_=self.ws.create_case('Example','reviewer');p=self.p/'facts.xlsx';w=Workbook();w.active.append(['Số lượng',9]);w.save(p);w.close();self.ws.import_source(p,'F','reviewer',approved=True,role='facts');self.ws.snapshot(case,['F'],'reviewer');r=propose_values(self.ws,'S',case,'2026-12-07');self.assertTrue(any(x['status']=='candidate' and len(x['candidates'][0]['evidence'])==2 for x in r['rows']))
    def test_56_candidate_stale(self):
        self.stage(self.doc());self.activate();case,_=self.ws.create_case('Example','reviewer');p=self.p/'facts.txt';p.write_text('name: Mẫu mới',encoding='utf-8');self.ws.import_source(p,'F','reviewer',approved=True,role='facts');self.ws.snapshot(case,['F'],'reviewer');self.ws.revoke('F','reviewer')
        with self.assertRaises(ValueError):propose_values(self.ws,'S',case,'2026-12-07')

    def test_57_apply_candidates(self):
        self.stage(self.doc());self.activate();case,_=self.ws.create_case('Synthetic','reviewer');p=self.p/'facts.txt';p.write_text('name: Mẫu mới\nSố lượng: 12\nNgày bắt đầu: 2026-12-01',encoding='utf-8');self.ws.import_source(p,'F','reviewer',approved=True,role='facts');self.ws.snapshot(case,['F'],'reviewer');r=propose_values(self.ws,'S',case,'2026-12-07');v,b=accept_candidates(self.ws,r,'2026-12-07',confirmed=True);dest=generate(self.ws,'S',2,v,self.p/'out','reviewer',confirmed=True,evidence_bundle=b);m=json.loads((dest/'manifest.json').read_text());self.assertEqual(len(m['source_evidence']),3);self.assertEqual(m['manual_fields'],[])
    def test_58_candidate_modified(self):
        self.stage(self.doc());self.activate();case,_=self.ws.create_case('Synthetic','reviewer');p=self.p/'facts.txt';p.write_text('name: Mẫu mới\nSố lượng: 12\nNgày bắt đầu: 2026-12-01',encoding='utf-8');self.ws.import_source(p,'F','reviewer',approved=True,role='facts');self.ws.snapshot(case,['F'],'reviewer');r=propose_values(self.ws,'S',case,'2026-12-07');v,b=accept_candidates(self.ws,r,'2026-12-07',confirmed=True);v['name']='Sửa tay';dest=generate(self.ws,'S',2,v,self.p/'out','reviewer',confirmed=True,evidence_bundle=b);m=json.loads((dest/'manifest.json').read_text());self.assertEqual(m['manual_fields'],['name']);self.assertNotIn('name',m['source_evidence'])
    def test_59_candidate_revoke_after_review(self):
        self.stage(self.doc());self.activate();case,_=self.ws.create_case('Synthetic','reviewer');p=self.p/'facts.txt';p.write_text('name: Mẫu mới',encoding='utf-8');self.ws.import_source(p,'F','reviewer',approved=True,role='facts');self.ws.snapshot(case,['F'],'reviewer');r=propose_values(self.ws,'S',case,'2026-12-07');self.ws.revoke('F','reviewer')
        with self.assertRaises(ValueError):accept_candidates(self.ws,r,'2026-12-07',confirmed=True)
    def test_60_candidate_conflict_not_applied(self):
        self.stage(self.doc());self.activate();case,_=self.ws.create_case('Synthetic','reviewer');p=self.p/'facts.txt';p.write_text('name: A\nname: B',encoding='utf-8');self.ws.import_source(p,'F','reviewer',approved=True,role='facts');self.ws.snapshot(case,['F'],'reviewer');r=propose_values(self.ws,'S',case,'2026-12-07');v,_=accept_candidates(self.ws,r,'2026-12-07',confirmed=True);self.assertEqual(v,{})

if __name__=='__main__':unittest.main()
