import json, tempfile, unittest
from pathlib import Path
from docx import Document
from docx.shared import Mm, Pt
from openpyxl import Workbook, load_workbook
from reportlab.pdfgen import canvas
from core import *

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name);self.w=Workspace(self.p/'work');self.asof='2026-12-07'
        self.a=self.p/'a.txt';self.a.write_text('Yêu cầu báo cáo kết quả khảo sát.\nĐề nghị tổng hợp số lượng phiếu.',encoding='utf-8')
        self.b=self.p/'b.txt';self.b.write_text('Đã tiếp nhận 12 phiếu khảo sát giả lập.\nĐã tổng hợp 12 phiếu.',encoding='utf-8')
    def tearDown(self):self.w.close();self.tmp.cleanup()
    def source(self):
        self.w.import_source(self.a,'A','reviewer','01/CV-TEST',approved=True,role='incoming');self.w.import_source(self.b,'B','reviewer',approved=True,role='facts')
        return self.w.source_refs(['A'],self.asof),self.w.source_refs(['B'],self.asof)
    def matrix(self):
        a,b=self.source();rows=extract_tasks(a);return [confirm_row(r,b[i]['quote'],[b[i]],'reviewer',self.w,self.asof) for i,r in enumerate(rows)]
    def meta(self):return {'kind':'report','issuer':'CƠ QUAN GIẢ LẬP A','recipient':'CƠ QUAN GIẢ LẬP B','subject':'Kết quả khảo sát','relation':'up','signer':'NGƯỜI KÝ GIẢ LẬP','number':'02/BC-TEST','date':'Hạ Long, ngày 07 tháng 12 năm 2026','incoming_number':'01/CV-TEST'}
    def xlsx(self,formula=False):
        p=self.p/'data.xlsx';w=Workbook();s=w.active;s.title='Data';s.append(['Nhóm','Số']);s.append(['A',2]);s.append(['A',3]);s.append(['B','=1+2' if formula else 4]);w.save(p);return p
    def doc(self):
        p=self.p/'sample.docx';d=Document();d.add_paragraph('Yêu cầu báo cáo');t=d.add_table(rows=1,cols=2);t.cell(0,0).text='Mẫu';t.cell(0,1).text='12';d.save(p);return p
    def test_txt(self):self.assertEqual(len(read_document(self.a)['segments']),2)
    def test_docx(self):self.assertIn({'locator':'T1R1C2','text':'12'},read_document(self.doc())['segments'])
    def test_pdf(self):
        p=self.p/'test.pdf';c=canvas.Canvas(str(p));c.drawString(60,780,'Synthetic PDF source');c.showPage();c.drawString(60,780,'Second page');c.save();self.assertTrue(any(x['locator'].startswith('P2') for x in read_document(p)['segments']))
    def test_pdf_scan_block(self):
        p=self.p/'scan.pdf';c=canvas.Canvas(str(p));c.rect(10,10,100,100);c.showPage();c.save();self.assertRaisesRegex(ValueError,'OCR',read_document,p)
    def test_xlsx(self):self.assertIn({'locator':'Data!B3','text':'3'},read_document(self.xlsx())['segments'])
    def test_formula_warning(self):self.assertTrue(read_document(self.xlsx(True))['warnings'])
    def test_aggregate(self):self.assertEqual(aggregate_survey(self.xlsx(),'Data','Nhóm','Số')[0]['total'],5)
    def test_aggregate_formula_block(self):self.assertRaises(ValueError,aggregate_survey,self.xlsx(True),'Data','Nhóm','Số')
    def test_aggregate_wrong_header(self):self.assertRaises(ValueError,aggregate_survey,self.xlsx(),'Data','X','Số')
    def test_import_requires_approval(self):self.assertRaises(ValueError,self.w.import_source,self.a,'A','r')
    def test_import_requires_reviewer(self):self.assertRaises(ValueError,self.w.import_source,self.a,'A','',approved=True)
    def test_object_copy(self):self.source();s=self.w.get('source','A');self.assertEqual(hash_bytes((self.w.root/s['object']).read_bytes()),s['sha256'])
    def test_versions(self):self.source();self.w.import_source(self.a,'A','r',approved=True);self.assertEqual(self.w.get('source','A')['version'],2);self.assertEqual(self.w.get('source','A',1)['version'],1)
    def test_persistence(self):self.source();self.w.close();self.w=Workspace(self.p/'work');self.assertEqual(self.w.get('source','A')['version'],1)
    def test_search(self):self.source();self.assertTrue(self.w.search('phiếu khảo sát',self.asof))
    def test_citation(self):a,b=self.source();self.assertTrue(self.w.verify(a[0],self.asof))
    def test_fake_citation(self):a,b=self.source();self.assertFalse(self.w.verify({**a[0],'quote':'123456789'},self.asof))
    def test_old_citation(self):a,b=self.source();self.w.import_source(self.a,'A','r',approved=True);self.assertFalse(self.w.verify(a[0],self.asof))
    def test_revoked(self):a,b=self.source();self.w.revoke('A','r');self.assertFalse(self.w.verify(a[0],self.asof))
    def test_expired(self):self.w.import_source(self.a,'A','r',effective_to='2026-01-01',approved=True);self.assertEqual(self.w.search('báo cáo',self.asof),[])
    def test_date(self):self.assertRaises(ValueError,self.w.import_source,self.a,'A','r',effective_from='2026-99-99',approved=True)
    def test_task_extract(self):a,b=self.source();self.assertEqual(len(extract_tasks(a)),2)
    def test_classify(self):self.assertEqual(classify('Yêu cầu báo cáo')[0],'report')
    def test_matrix(self):self.assertEqual(check_matrix(self.matrix(),self.w,self.asof),[])
    def test_matrix_tamper(self):r=self.matrix();r[0]['answer']='Thêm 99 phiếu';self.assertTrue(check_matrix(r,self.w,self.asof))
    def test_matrix_stale(self):r=self.matrix();self.w.revoke('B','r');self.assertTrue(check_matrix(r,self.w,self.asof))
    def test_matrix_missing(self):a,b=self.source();self.assertTrue(check_matrix(extract_tasks(a),self.w,self.asof))
    def test_confirm_no_evidence(self):a,b=self.source();self.assertRaises(ValueError,confirm_row,extract_tasks(a)[0],'12',[],'r',self.w,self.asof)
    def test_case_dirs(self):i,p=self.w.create_case('Test','r');self.assertEqual(len(list(p.iterdir())),5)
    def test_regen(self):self.source();i,p=self.w.create_case('Test','r');self.w.snapshot(i,['A','B'],'r');self.assertEqual(self.w.regenerate_check(i),[]);self.w.import_source(self.a,'A','r',approved=True);self.assertEqual(self.w.regenerate_check(i),['A'])
    def test_learning(self):self.w.learn('R','report','a','b','Không dùng số cũ','r',True,True);self.assertEqual(len(self.w.lessons('report','số')),1)
    def test_learning_no_consent(self):self.assertRaises(ValueError,self.w.learn,'R','report','a','b','rule','r',True,False)
    def test_learning_kind(self):self.w.learn('R','report','a','b','rule','r',True,True);self.assertEqual(self.w.lessons('reply','rule'),[])
    def test_org(self):self.w.org_config('O',{'issuer':'A','recipients':{'up':['B']}},'r');self.assertEqual(self.w.suggest_recipients('O','up'),['B'])
    def test_report(self):r=self.matrix();d=create_draft(self.meta(),r,self.w,self.asof,aggregate_survey(self.xlsx(),'Data','Nhóm','Số'));self.assertIn('tổng 5','\n'.join(d['body']));self.assertEqual(d['status'],'DRAFT_ONLY')
    def test_missing_meta(self):d=create_draft({'kind':'reply'},[],self.w,self.asof);self.assertIn('Thiếu incoming_number',d['warnings'])
    def test_docx_export(self):d=create_draft(self.meta(),self.matrix(),self.w,self.asof);p=export_docx(d,self.p/'out.docx');self.assertEqual(validate_docx(p)['errors'],[]);self.assertIn('DỰ THẢO',Document(p).paragraphs[0].text)
    def test_docx_format_fail(self):self.assertTrue(validate_docx(self.doc())['errors'])
    def test_specialized_profile_fail_closed(self):self.assertTrue(validate_docx(self.doc(),'party')['errors'])
    def test_template_split_run(self):
        p=self.p/'template.docx';d=Document();r=d.add_paragraph();r.add_run('Tên: {{na').bold=True;r.add_run('me}} cuối');d.add_table(rows=1,cols=1).cell(0,0).text='{{metric}}';d.save(p)
        self.w.update_template('T',p,'r',True);self.assertEqual(self.w.get('template','T')['profile']['fields'],['metric','name']);o=self.w.fill_template('T',{'name':'Giả lập','metric':'12'},self.p/'filled.docx');out=Document(o);self.assertIn('Tên: Giả lập cuối',out.paragraphs[1].text);self.assertEqual(out.tables[0].cell(0,0).text,'12');self.assertIn('{{na',Document(p).paragraphs[0].text)
    def test_template_approval(self):self.assertRaises(ValueError,self.w.update_template,'T',self.doc(),'r',False)
    def test_template_versions(self):p=self.doc();self.w.update_template('T',p,'r',True);self.w.update_template('T',p,'r',True);self.assertEqual(self.w.get('template','T')['version'],2)
    def test_no_overwrite(self):self.assertRaises(FileExistsError,no_overwrite,self.a)
    def test_export_matrix(self):p=export_matrix(self.matrix(),self.p/'matrix.xlsx');w=load_workbook(p);self.assertEqual(w.active.max_row,3);w.close()
    def test_formula_injection(self):r=self.matrix();r[0]['answer']='=1+2';p=export_matrix(r,self.p/'matrix.xlsx');w=load_workbook(p);self.assertNotEqual(w.active['D2'].data_type,'f');w.close()
    def transport(self,result):
        def call(path,body=None):
            if path=='/api/tags':return {'models':[{'name':'qwen3.5:4b'}]}
            if path=='/api/show':return {'model_info':{}}
            return {'message':{'content':json.dumps(result)}}
        return call
    def test_ai_reason(self):a,b=self.source();ai=LocalAI(transport=self.transport({'tasks':[{'ref':'E1','quote':'Yêu cầu báo cáo','proposal':'Soạn báo cáo'}]}));self.assertEqual(ai.reason(a)[0]['status'],'proposal_only')
    def test_ai_fake_ref(self):a,b=self.source();ai=LocalAI(transport=self.transport({'tasks':[{'ref':'E99','quote':'Yêu cầu báo cáo','proposal':'Soạn báo cáo'}]}));self.assertRaises(ValueError,ai.reason,a)
    def test_ai_cloud(self):self.assertRaises(ValueError,LocalAI,'qwen:cloud')
    def test_ai_not_installed(self):ai=LocalAI(transport=lambda *a:{'models':[]});self.assertRaises(ValueError,ai.check)
    def test_ai_compose(self):d=create_draft(self.meta(),self.matrix(),self.w,self.asof);ai=LocalAI(transport=self.transport({'paragraphs':[{'text':'Đã tổng hợp 12 phiếu.','task_ids':['T001','T002']}]}));self.assertEqual(ai.compose(d)['status'],'proposal_only')
    def test_ai_hallucinated_number(self):d=create_draft(self.meta(),self.matrix(),self.w,self.asof);ai=LocalAI(transport=self.transport({'paragraphs':[{'text':'Đã tổng hợp 99 phiếu.','task_ids':['T001','T002']}]}));self.assertRaises(ValueError,ai.compose,d)
    def test_ai_omission(self):d=create_draft(self.meta(),self.matrix(),self.w,self.asof);ai=LocalAI(transport=self.transport({'paragraphs':[{'text':'12 phiếu.','task_ids':['T001']}]}));self.assertRaises(ValueError,ai.compose,d)
    def test_ai_invalid_task(self):d=create_draft(self.meta(),self.matrix(),self.w,self.asof);ai=LocalAI(transport=self.transport({'paragraphs':[{'text':'12 phiếu.','task_ids':['T999']}]}));self.assertRaises(ValueError,ai.compose,d)
    def test_source_object_tamper(self):
        a,b=self.source();source=self.w.get('source','A');(self.w.root/source['object']).write_text('changed');self.assertFalse(self.w.verify(a[0],self.asof))
    def test_task_requirement_tamper(self):
        r=self.matrix();r[0]['requirement']='changed';self.assertTrue(check_matrix(r,self.w,self.asof))
    def test_case_scope(self):
        self.source();self.assertEqual(self.w.search('phiếu',self.asof,source_ids=['A'],roles=['facts']),[])
    def test_ai_apply_review(self):
        d=create_draft(self.meta(),self.matrix(),self.w,self.asof);ai=LocalAI(transport=self.transport({'paragraphs':[{'text':'Đã tổng hợp 12 phiếu.','task_ids':['T001','T002']}]}));p=ai.compose(d);self.assertRaises(ValueError,apply_ai_proposal,d,p,'r');out=apply_ai_proposal(d,p,'r',True);self.assertEqual(out['status'],'DRAFT_ONLY');self.assertEqual(out['original_body'],d['body']);self.assertEqual(out['ai_review']['reviewer'],'r')
    def test_ai_apply_stale(self):
        d=create_draft(self.meta(),self.matrix(),self.w,self.asof);ai=LocalAI(transport=self.transport({'paragraphs':[{'text':'Đã tổng hợp 12 phiếu.','task_ids':['T001','T002']}]}));p=ai.compose(d);d['body'].append('changed');self.assertRaises(ValueError,apply_ai_proposal,d,p,'r',True)
    def test_full_multisource_workflow(self):
        p=self.doc();self.w.import_source(p,'D','r',approved=True,role='incoming');x=self.xlsx();self.w.import_source(x,'X','r',approved=True,role='facts');pdf=self.p/'e.pdf';c=canvas.Canvas(str(pdf));c.drawString(50,780,'Synthetic evidence: 12 forms.');c.save();self.w.import_source(pdf,'P','r',approved=True,role='facts');case,folder=self.w.create_case('Synthetic integration','r');self.w.snapshot(case,['D','X','P'],'r');rows=extract_tasks(self.w.source_refs(['D'],self.asof));refs=self.w.source_refs(['X','P'],self.asof);rows=[confirm_row(r,'Số liệu thử nghiệm: 12 phiếu.',[refs[-1]],'r',self.w,self.asof) for r in rows];draft=create_draft(self.meta(),rows,self.w,self.asof,aggregate_survey(x,'Data','Nhóm','Số'));output=export_docx(draft,folder/'05-exports'/'draft.docx');matrix=export_matrix(rows,folder/'05-exports'/'matrix.xlsx');self.assertTrue(output.exists() and matrix.exists());self.assertEqual(check_matrix(rows,self.w,self.asof),[]);self.assertEqual(validate_docx(output)['errors'],[]);self.assertEqual(self.w.regenerate_check(case),[])
if __name__=='__main__':unittest.main()
