import unittest,tempfile,json,copy
from pathlib import Path
from core import Workspace,confirm_row,create_draft,export_docx,validate_docx,LocalAI,digest
from style_engine import *
from style_eval import lint_benchmark,writing_benchmark,blind_packet

class StyleTests(unittest.TestCase):
    def test_catalog_counts(self):self.assertEqual((len(CAT['terms']),len(PROFILES),len(CAT['phrases'])),(50,13,32))
    def test_catalog_unique(self):self.assertEqual(len({x['term'] for x in CAT['terms']}),50)
    def test_report_profiles(self):self.assertEqual(sum(x['kind']=='report' for x in PROFILES.values()),8)
    def test_profiles_all_kinds(self):self.assertEqual({x['kind'] for x in PROFILES.values()},set(KINDS))
    def test_profile_wrong_kind(self):
        with self.assertRaises(ValueError):profile_for('plan','reply')
    def test_profile_copy(self):
        p=profile_for('plan');p['sections'].clear();self.assertTrue(profile_for('plan')['sections'])
    def test_guidance_filters_relation(self):self.assertTrue(all(x['relation'] in ('peer','any') for x in guidance('reply','peer')['phrases']))
    def test_guidance_filters_kind(self):self.assertTrue(all('report' in x['kinds'] for x in guidance('report','up')['phrases']))
    def test_term_search(self):self.assertTrue(any(x['term']=='Phúc đáp' for x in guidance('reply','up',query='phuc dap')['terms']))
    def test_bad_relation(self):
        with self.assertRaises(ValueError):audit('a','reply','unknown')
    def flags(self,t,rel='up'):return {x['rule'] for x in audit(t,'report',rel)['findings']}
    def test_vague(self):self.assertIn('VAGUE_RESULT',self.flags('Đạt được những kết quả nhất định.'))
    def test_exact_good_data(self):self.assertFalse(self.flags('Tiếp nhận 12 phiếu.'))
    def test_redundancy(self):self.assertIn('REDUNDANT',self.flags('Phối hợp cùng với cơ quan.'))
    def test_colloquial(self):self.assertIn('COLLOQUIAL',self.flags('Nói chung là như vậy.'))
    def test_approval_claim(self):self.assertIn('UNAPPROVED_CLAIM',self.flags('Đã được phê duyệt.'))
    def test_missing(self):self.assertIn('MISSING',self.flags('[CẦN BỔ SUNG: nội dung]'))
    def test_authority_up(self):self.assertIn('AUTHORITY_TONE',self.flags('Yêu cầu cơ quan A.'))
    def test_authority_peer(self):self.assertIn('AUTHORITY_TONE',self.flags('Buộc quý cơ quan A.','peer'))
    def test_authority_down_not_certification(self):self.assertNotIn('AUTHORITY_TONE',self.flags('Yêu cầu cơ quan A.','down'))
    def test_no_data_zero(self):self.assertIn('NO_DATA_ZERO',self.flags('Chưa có số liệu, tính là 0.'))
    def test_no_data_good(self):self.assertNotIn('NO_DATA_ZERO',self.flags('Chưa có số liệu.'))
    def test_long(self):self.assertIn('LONG_SENTENCE',self.flags(' '.join(['từ']*50)))
    def test_punctuation(self):self.assertIn('PUNCTUATION',self.flags('Đề nghị , phản hồi!!'))
    def test_line(self):self.assertEqual(audit('Báo cáo.\nĐạt kết quả tốt.','report','up')['findings'][0]['line'],2)
    def test_lint_baseline(self):
        r=lint_benchmark();self.assertEqual((r['cases'],r['exact'],r['tp'],r['fp'],r['fn']),(32,27,17,2,3))

class WorkspaceStyleTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.p=Path(self.t.name);self.ws=Workspace(self.p/'ws');self.date='2026-12-07'
        p=self.p/'incoming.txt';p.write_text('Yêu cầu báo cáo kỳ hiện tại.\nĐề nghị tổng hợp kết quả.',encoding='utf-8');self.ws.import_source(p,'A','reviewer',approved=True,role='incoming')
        f=self.p/'facts.txt';f.write_text('Kỳ hiện tại: tháng 12.\nĐã tiếp nhận 12 hồ sơ.',encoding='utf-8');self.ws.import_source(f,'B','reviewer',approved=True,role='facts')
        ins=self.ws.source_refs(['A'],self.date);fs=self.ws.source_refs(['B'],self.date);self.rows=[]
        for i,(a,b) in enumerate(zip(ins,fs),1):
            r={'task_id':f'T{i:03}','requirement':a['quote'],'source':a,'status':'pending','answer':'','evidence':[]};self.rows.append(confirm_row(r,b['quote'],[b],'reviewer',self.ws,self.date))
        self.meta={'kind':'report','relation':'up','issuer':'CO QUAN A','recipient':'CO QUAN B','subject':'Tong hop gia lap','number':'01/BC-A','date':'Ngay 07/12/2026','signer':'TEST','incoming_number':'01/CV-GIALAP'}
        self.d=create_draft(self.meta,self.rows,self.ws,self.date);self.assign={'T001':'scope','T002':'results'};self.before='Đạt được những kết quả nhất định.';self.after='Đã tiếp nhận 12 hồ sơ.'
    def tearDown(self):self.ws.close();self.t.cleanup()
    def proposal(self):return structure(self.d,'report_periodic',self.assign,self.ws,self.date)
    def learning(self):return propose_lessons(self.before,self.after,'report','up','report_periodic')
    def saved(self):return save_lessons(self.ws,self.learning(),self.before,self.after,['VAGUE_RESULT'],'reviewer',approved=True,consent=True)
    def test_structure_preserves_answers(self):
        p=self.proposal();self.assertEqual([x['task_id'] for x in p['mapping']],['T001','T002']);self.assertTrue(all(r['answer'] in p['body'] for r in self.rows))
    def test_structure_no_new_numbers_except_headings(self):self.assertEqual([x['answer_hash'] for x in self.proposal()['mapping']],[digest(r['answer']) for r in self.rows])
    def test_structure_missing_mapping(self):
        with self.assertRaises(ValueError):structure(self.d,'report_periodic',{'T001':'scope'},self.ws,self.date)
    def test_structure_invalid_section(self):
        with self.assertRaises(ValueError):structure(self.d,'report_periodic',{'T001':'scope','T002':'bad'},self.ws,self.date)
    def test_structure_missing_section_marker(self):self.assertIn('[CẦN BỔ SUNG]', '\n'.join(structure(self.d,'report_periodic',{'T001':'results','T002':'results'},self.ws,self.date)['body']))
    def test_structure_pending(self):
        d=copy.deepcopy(self.d);d['matrix'][0]['status']='pending'
        with self.assertRaises(ValueError):structure(d,'report_periodic',self.assign,self.ws,self.date)
    def test_structure_reject_duplicate(self):
        d=copy.deepcopy(self.d);d['matrix'].append(d['matrix'][0]);
        with self.assertRaises(ValueError):structure(d,'report_periodic',self.assign,self.ws,self.date)
    def test_apply_structure_review(self):self.assertEqual(apply_structure(self.d,self.proposal(),self.ws,self.date,'reviewer',True)['status'],'DRAFT_ONLY')
    def test_apply_requires_approval(self):
        with self.assertRaises(ValueError):apply_structure(self.d,self.proposal(),self.ws,self.date,'reviewer')
    def test_apply_detects_changed_proposal(self):
        p=self.proposal();p['body'].append('Invented')
        with self.assertRaises(ValueError):apply_structure(self.d,p,self.ws,self.date,'reviewer',True)
    def test_apply_detects_changed_draft(self):
        p=self.proposal();d=copy.deepcopy(self.d);d['meta']['subject']='changed'
        with self.assertRaises(ValueError):apply_structure(d,p,self.ws,self.date,'reviewer',True)
    def test_apply_detects_revoked_source(self):
        p=self.proposal();self.ws.revoke('B','reviewer')
        with self.assertRaises(ValueError):apply_structure(self.d,p,self.ws,self.date,'reviewer',True)
    def test_export_real_docx(self):
        from docx import Document
        d=apply_structure(self.d,self.proposal(),self.ws,self.date,'reviewer',True);p=self.p/'draft.docx';export_docx(d,p);txt='\n'.join(x.text for x in Document(p).paragraphs);self.assertIn('Đã tiếp nhận 12 hồ sơ.',txt);self.assertIn('DỰ THẢO',txt);self.assertFalse(validate_docx(p)['complete'])
    def test_learning_candidates(self):self.assertEqual([x['rule_id'] for x in self.learning()['candidates']],['VAGUE_RESULT'])
    def test_learning_identical(self):
        with self.assertRaises(ValueError):propose_lessons(self.after,self.after,'report','up','report_periodic')
    def test_learning_no_consent(self):
        with self.assertRaises(ValueError):save_lessons(self.ws,self.learning(),self.before,self.after,['VAGUE_RESULT'],'reviewer',approved=True)
    def test_learning_no_facts_stored(self):
        s=self.saved();r=self.ws.get('lesson',s['id']);self.assertNotIn('before',r);self.assertNotIn('after',r);self.assertNotIn('12 hồ sơ',json.dumps(r,ensure_ascii=False));self.assertEqual(r['mode'],'style_rule_only')
    def test_learning_no_generic_leak(self):self.saved();self.assertEqual(self.ws.lessons('report','kết quả'),[])
    def test_learning_scope(self):
        self.saved();self.assertEqual(len(scoped_lessons(self.ws,'report','up','report_periodic')),1);self.assertFalse(scoped_lessons(self.ws,'report','peer','report_periodic'));self.assertFalse(scoped_lessons(self.ws,'report','up','report_final'))
    def test_learning_invalid_selection(self):
        with self.assertRaises(ValueError):save_lessons(self.ws,self.learning(),self.before,self.after,['fake'],'reviewer',approved=True,consent=True)
    def test_learning_changed_text(self):
        with self.assertRaises(ValueError):save_lessons(self.ws,self.learning(),self.before,'changed',['VAGUE_RESULT'],'reviewer',approved=True,consent=True)
    def test_learning_unsafe_inference_not_learned(self):self.assertFalse(propose_lessons('Đã được phê duyệt.','Chưa xác minh.','submission','up','submission')['candidates'])
    def test_revoke_preserves_old(self):
        r=self.saved();revoke_lesson(self.ws,r['id'],'reviewer',approved=True);self.assertFalse(scoped_lessons(self.ws,'report','up','report_periodic'));self.assertEqual(self.ws.get('lesson',r['id'],1)['status'],'approved')
    def test_context_rules_only(self):
        self.saved();rules,m=style_context(self.ws,'report','up','report_periodic');self.assertEqual(len(rules),3);self.assertEqual(len(m),1);self.assertTrue(all(set(x)=={'rule'} for x in rules));self.assertTrue(check_style_context(self.ws,m))
    def test_context_stale(self):
        r=self.saved();_,m=style_context(self.ws,'report','up','report_periodic');revoke_lesson(self.ws,r['id'],'reviewer',approved=True)
        with self.assertRaises(ValueError):check_style_context(self.ws,m)
    def test_local_mock_style_payload(self):
        self.saved();rules,_=style_context(self.ws,'report','up','report_periodic');payloads=[]
        def mock(path,body=None):
            if path=='/api/tags':return {'models':[{'name':'qwen3.5:4b'}]}
            if path=='/api/show':return {}
            payloads.append(json.loads(body['messages'][1]['content']));return {'message':{'content':json.dumps({'paragraphs':[{'text':r['answer'],'task_ids':[r['task_id']]} for r in self.rows]})}}
        result=LocalAI(transport=mock).compose(self.d,rules);self.assertEqual(result['status'],'proposal_only');self.assertEqual(len(payloads[0]['style_rules']),3);self.assertNotIn(self.before,str(payloads[0]))

class WritingEvalTests(unittest.TestCase):
    def test_blocked(self):
        class AI:
            def check(self):raise ConnectionError('mock blocked')
        self.assertEqual(writing_benchmark('qwen3.5:4b',ai=AI())['status'],'blocked')
    def test_mock_and_blind(self):
        class AI:
            fingerprint='mock';
            def check(self):return None
            def compose(self,d,ls):return {'paragraphs':[{'text':r['answer'],'task_ids':[r['task_id']]} for r in d['matrix']]}
        r=writing_benchmark('qwen3.5:4b',ai=AI());self.assertEqual(len(r['cases']),12);b,k=blind_packet(r);self.assertEqual(len(b['items']),12);self.assertNotIn('model',b);self.assertTrue(all(x['critical_failure'] is None for x in b['items']))

if __name__=='__main__':unittest.main()
