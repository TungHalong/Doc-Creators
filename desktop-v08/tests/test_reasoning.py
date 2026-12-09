import json, tempfile, unittest
from pathlib import Path
from core import Workspace, LocalAI, check_matrix, confirm_row
from reasoning import *

DATE='2026-12-07'
class ReasoningTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.ws=Workspace(self.root/'work');self.case,_=self.ws.create_case('Synthetic administrative case','reviewer')
        self.add('A','Yêu cầu báo cáo kết quả khảo sát.\nĐề nghị lập kế hoạch tổ chức hội nghị.\nNội dung tham khảo không phải yêu cầu.','incoming')
        self.add('B','Kết quả khảo sát đã có dữ liệu tổng hợp.','facts')
        self.add('R','Quy trình báo cáo kết quả khảo sát cần có phần đánh giá.','reference')
        self.add('OTHER','Kết quả khảo sát có 999 phiếu.','facts')
        self.ws.snapshot(self.case,['A','B'],'reviewer')
    def tearDown(self):self.ws.close();self.tmp.cleanup()
    def add(self,id,text,role):
        p=self.root/(id+'.txt');p.write_text(text,encoding='utf-8');self.ws.import_source(p,id,'reviewer',approved=True,role=role)
    def ctx(self):return prepare(self.ws,self.case,DATE)
    def plan(self):return propose_case(self.ctx())
    def mock(self,tasks,done='stop'):
        def transport(path,body=None):
            if path=='/api/tags':return {'models':[{'name':'local:4b'}]}
            if path=='/api/show':return {'model_info':{}}
            if path=='/api/chat':return {'message':{'content':json.dumps({'tasks':tasks},ensure_ascii=False)},'done_reason':done}
            raise AssertionError(path)
        return CaseAI('local:4b',transport=transport)
    def task(self,**kw):return {'ref':'I1','quote':'Yêu cầu báo cáo kết quả khảo sát.','purpose':'Lập báo cáo kết quả khảo sát','scope':'unclear','product_kinds':['report'],'related_refs':[],**kw}
    def test_scope_other_case(self):self.assertNotIn('OTHER',[x['id'] for x in self.ctx()['related']])
    def test_reference_role(self):self.assertIn('R',[x['id'] for x in self.ctx()['related']])
    def test_rule_products(self):self.assertEqual({p['kind'] for p in self.plan()['products']},{'report','plan'})
    def test_unclassified_retained(self):self.assertEqual(len(self.plan()['unclassified']),1)
    def test_plan_only_proposals(self):self.assertTrue(all(x['scope']=='unclear' for x in self.plan()['tasks']))
    def test_product_traceability(self):self.assertTrue(all(x['task_ids'] for x in self.plan()['products']))
    def test_rank_relevant(self):self.assertTrue(rank_refs('khảo sát',self.ctx()['related']))
    def test_rank_irrelevant(self):self.assertEqual(rank_refs('xyz12345',self.ctx()['related']),[])
    def test_split_no_loss(self):
        r={**self.ctx()['incoming'][0],'quote':'a'*10000};pieces=[s for b in batches([r]) for s in b];self.assertEqual(''.join(p['quote'] for p in pieces),r['quote'])
    def test_ai_valid(self):self.assertEqual(propose_case(self.ctx(),self.mock([self.task()]))['mode'],'local_llm_plus_rules')
    def test_ai_rule_fallback(self):self.assertEqual(len(propose_case(self.ctx(),self.mock([]))['tasks']),2)
    def test_ai_fake_anchor(self):self.assertRaises(ValueError,propose_case,self.ctx(),self.mock([self.task(ref='I99')]))
    def test_ai_fake_quote(self):self.assertRaises(ValueError,propose_case,self.ctx(),self.mock([self.task(quote='Không có')]))
    def test_ai_fake_related(self):self.assertRaises(ValueError,propose_case,self.ctx(),self.mock([self.task(related_refs=['R99'])]))
    def test_ai_invalid_scope(self):self.assertRaises(ValueError,propose_case,self.ctx(),self.mock([self.task(scope='authorized')]))
    def test_ai_invalid_kind(self):self.assertRaises(ValueError,propose_case,self.ctx(),self.mock([self.task(product_kinds=['invented'])]))
    def test_ai_invented_number(self):self.assertRaises(ValueError,propose_case,self.ctx(),self.mock([self.task(purpose='Tổng hợp 999 phiếu')]))
    def test_ai_truncated_output(self):self.assertRaises(ValueError,propose_case,self.ctx(),self.mock([],done='length'))
    def test_manual_candidate(self):
        p=add_manual_candidate(self.ws,self.plan(),self.case,DATE,0,'notice','reviewer',confirmed=True);self.assertEqual(len(p['tasks']),3);self.assertEqual(p['unclassified'],[]);self.assertTrue(verify_plan(self.ws,p,self.case,DATE));self.assertEqual(p['tasks'][-1]['origin'],'manual_candidate')
    def test_manual_requires_approval(self):self.assertRaises(ValueError,add_manual_candidate,self.ws,self.plan(),self.case,DATE,0,'notice','r')
    def test_plan_accept(self):
        p=self.plan();rows=accept_plan(self.ws,p,self.case,DATE,['T001'],'reviewer',confirmed=True);self.assertEqual(rows[0]['status'],'pending');self.assertTrue(check_matrix(rows,self.ws,DATE));self.assertEqual(self.ws.get('plan',self.case)['selected'],['T001'])
    def test_plan_refuses_no_approval(self):self.assertRaises(ValueError,accept_plan,self.ws,self.plan(),self.case,DATE,['T001'],'r')
    def test_plan_refuses_unknown_id(self):self.assertRaises(ValueError,accept_plan,self.ws,self.plan(),self.case,DATE,['T999'],'r',confirmed=True)
    def test_plan_modified(self):
        p=self.plan();p['products']=[];self.assertRaises(ValueError,verify_plan,self.ws,p,self.case,DATE)
    def test_plan_stale_source(self):
        p=self.plan();self.add('A','Yêu cầu báo cáo nội dung khác.','incoming');self.assertRaises(ValueError,verify_plan,self.ws,p,self.case,DATE)
    def test_plan_stale_reference(self):
        p=self.plan();self.ws.revoke('R','reviewer');self.assertRaises(ValueError,verify_plan,self.ws,p,self.case,DATE)
    def test_plan_tampered_original(self):
        s=self.ws.get('source','A');p=self.plan();(self.ws.root/s['object']).write_text('changed');self.assertRaises(ValueError,verify_plan,self.ws,p,self.case,DATE)
    def test_workflow(self):
        workflow_record(self.ws,'W','report','báo cáo kết quả khảo sát',['Xác minh số liệu','Đối chiếu nguồn'],'r',approved=True,consent=True);self.assertEqual(len(self.plan()['workflow_suggestions']),1)
    def test_workflow_no_consent(self):self.assertRaises(ValueError,workflow_record,self.ws,'W','report','báo cáo',['Đối chiếu'],'r',approved=True)
    def test_workflow_stale(self):
        workflow_record(self.ws,'W','report','báo cáo',['Xác minh'],'r',approved=True,consent=True);p=self.plan();workflow_record(self.ws,'W','report','báo cáo',['Kiểm tra'],'r',approved=True,consent=True);self.assertRaises(ValueError,verify_plan,self.ws,p,self.case,DATE)
    def test_diff(self):self.assertEqual(compare_approved('Trước\nA','Sau\nA')['changes'][0]['type'],'replace')
    def test_style_approved(self):
        p={**compare_approved('a','b'),'kind':'report','status':'proposal_only'};approve_style(self.ws,p,'a','b',['Nêu kết quả trước'],'r',approved=True,consent=True);self.assertEqual(len(self.ws.lessons('report','kết quả')),1)
    def test_style_changed(self):
        p={**compare_approved('a','b'),'kind':'report','status':'proposal_only'};self.assertRaises(ValueError,approve_style,self.ws,p,'a','c',['Nêu kết quả'],'r',approved=True,consent=True)
    def test_style_number(self):
        p={**compare_approved('a','b'),'kind':'report','status':'proposal_only'};self.assertRaises(ValueError,approve_style,self.ws,p,'a','b',['Đã nhận 999 phiếu'],'r',approved=True,consent=True)
    def test_style_mock(self):
        def transport(path,body=None):
            if path=='/api/tags':return {'models':[{'name':'local:4b'}]}
            if path=='/api/show':return {'model_info':{}}
            if path=='/api/chat':return {'message':{'content':json.dumps({'rules':['Nêu kết quả trước']})}}
        self.assertEqual(propose_style(LocalAI('local:4b',transport=transport),'a','b','report')['rules'],['Nêu kết quả trước'])
    def test_style_same(self):self.assertEqual(propose_style(None,'a','a','report')['rules'],[])
    def test_learning_context_no_old_facts_prompt(self):
        self.ws.learn('L','report','Dữ kiện cũ 12345','Dữ kiện cũ 67890','Tách mục kết quả','r',True,True);ctx=self.ctx();captured=[]
        def transport(path,body=None):
            if path=='/api/tags':return {'models':[{'name':'local:4b'}]}
            if path=='/api/show':return {'model_info':{}}
            captured.append(body);return {'message':{'content':'{"tasks":[]}'}}
        propose_case(ctx,CaseAI('local:4b',transport=transport));self.assertNotIn('67890',json.dumps(captured));self.assertNotIn('12345',json.dumps(captured))
if __name__=='__main__':unittest.main()
