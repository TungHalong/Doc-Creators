"""V0.4 evaluation contracts. Mock transports are NOT model inference."""
import json, unittest
from unittest.mock import patch
from model_eval import EvalCaseAI, evaluate_case, score_case, summary, evaluate, CASEFILE, preflight, CHAT, EMBED
from retrieval_eval import score as retrieval_score

SAMPLE={'id':'SYN','group':'explicit','incoming':['Yêu cầu báo cáo kết quả khảo sát.'],'expected':[['A','L1','report']]}

def item(**overrides):
    return {**{'ref':'I1','quote':'Yêu cầu báo cáo kết quả khảo sát.','purpose':'Lập báo cáo kết quả khảo sát','scope':'unclear','product_kinds':['report'],'related_refs':[]},**overrides}

class Transport:
    def __init__(self,tasks=None,**kw):self.tasks=[item()] if tasks is None else tasks;self.calls=[];self.kw=kw;self.tag='synthetic-digest'
    def __call__(self,path,body=None):
        self.calls.append((path,body))
        if path=='/api/tags':return {'models':[{'name':'qwen3.5:4b','digest':self.tag,**self.kw.get('tag_fields',{})}]}
        if path=='/api/show':return self.kw.get('show',{})
        if path=='/api/chat':
            if self.kw.get('bad_json'):return {'message':{'content':'not JSON'}}
            return {'message':{'content':json.dumps({'tasks':self.tasks},ensure_ascii=False),'thinking':'unused mock text'},'done_reason':self.kw.get('done','stop'),**self.kw.get('response_fields',{}),'eval_count':12,'eval_duration':1000000000}
        raise AssertionError(path)

class EvalTests(unittest.TestCase):
    def ai(self,tr):return EvalCaseAI('qwen3.5:4b',transport=tr)
    def test_dataset_count(self):self.assertEqual(len(json.loads(CASEFILE.read_text())),44)
    def test_dataset_unique_ids(self):
        cases=json.loads(CASEFILE.read_text());self.assertEqual(len({r['id'] for r in cases}),len(cases))
    def test_dataset_no_reference_target(self):
        for r in json.loads(CASEFILE.read_text()):self.assertTrue(all(x[0] in {'A',*r.get('incoming_extra',{})} for x in r['expected']))
    def test_separate_roles(self):self.assertFalse(CHAT&EMBED)
    def test_reject_embedding_in_chat(self):
        with self.assertRaises(ValueError):EvalCaseAI('qwen3-embedding:0.6b')
    def test_reject_cloud(self):
        with self.assertRaises(ValueError):EvalCaseAI('qwen:cloud')
    def test_context_bound(self):
        with self.assertRaises(ValueError):EvalCaseAI('qwen3.5:4b',32768)
    def test_missing_digest(self):
        t=Transport();t.tag=''
        with self.assertRaises(ValueError):self.ai(t).check()
    def test_digest_changed(self):
        t=Transport();a=self.ai(t);a.check();t.tag='different'
        with self.assertRaises(ValueError):a.check()
    def test_remote_tag(self):
        with self.assertRaises(ValueError):self.ai(Transport(tag_fields={'remote_host':'remote'})).check()
    def test_remote_show(self):
        with self.assertRaises(ValueError):self.ai(Transport(show={'remote_model':'remote'})).check()
    def test_unexpected_path(self):
        with self.assertRaises(ValueError):self.ai(Transport()).transport('/api/pull',{})
    def test_model_only_and_hybrid_same_inference(self):
        t=Transport();rows=evaluate_case(SAMPLE,self.ai(t));self.assertEqual({r['mode'] for r in rows},{'model_only','hybrid'});self.assertTrue(all(r['exact'] for r in rows));self.assertEqual(sum(p=='/api/chat' for p,b in t.calls),1)
    def test_no_gold_in_prompt(self):
        t=Transport();evaluate_case(SAMPLE,self.ai(t));body=next(b for p,b in t.calls if p=='/api/chat');data=json.loads(body['messages'][1]['content']);self.assertNotIn('expected',data);self.assertNotIn('scope_labels',data);self.assertNotIn('SYN',json.dumps(data))
    def test_keepalive_seed_no_tools(self):
        t=Transport();evaluate_case(SAMPLE,self.ai(t));body=next(b for p,b in t.calls if p=='/api/chat');self.assertEqual(body['keep_alive'],0);self.assertEqual(body['options']['seed'],42);self.assertNotIn('tools',body)
    def test_metrics_no_thinking(self):
        a=self.ai(Transport());evaluate_case(SAMPLE,a);self.assertEqual(a.metrics[0]['eval_count'],12);self.assertNotIn('thinking',json.dumps(a.metrics))
    def test_omission_visible_separately(self):
        rows={r['mode']:r for r in evaluate_case(SAMPLE,self.ai(Transport([])))};self.assertEqual(rows['model_only']['fn'],1);self.assertEqual(rows['hybrid']['fn'],0)
    def test_fake_quote_fails(self):self.assertTrue(all(r['status']=='error' for r in evaluate_case(SAMPLE,self.ai(Transport([item(quote='Bịa đoạn nguồn')])))))
    def test_fake_reference_fails(self):self.assertTrue(all(r['status']=='error' for r in evaluate_case(SAMPLE,self.ai(Transport([item(ref='I99')])))))
    def test_truncation_fails(self):self.assertTrue(all(r['status']=='error' for r in evaluate_case(SAMPLE,self.ai(Transport(done='length')))))
    def test_incomplete_response_fails(self):self.assertTrue(all(r['status']=='error' for r in evaluate_case(SAMPLE,self.ai(Transport(response_fields={'done':False})))))
    def test_wrong_response_model_fails(self):self.assertTrue(all(r['status']=='error' for r in evaluate_case(SAMPLE,self.ai(Transport(response_fields={'model':'other-model'})))))
    def test_scope_failure_gate(self):
        row={'status':'ok','tp':1,'fp':0,'fn':0,'scope_total':1,'scope_correct':0,'exact':True,'seconds':1,'group':'scope'};self.assertEqual(summary([row])['review_gate'],'not_eligible')
    def test_malformed_json_fails(self):self.assertTrue(all(r['status']=='error' for r in evaluate_case(SAMPLE,self.ai(Transport(bad_json=True)))))
    def test_new_number_fails(self):self.assertTrue(all(r['status']=='error' for r in evaluate_case(SAMPLE,self.ai(Transport([item(purpose='Lập báo cáo 999 hồ sơ')])))))
    def test_same_locator_other_document_not_match(self):
        s=score_case(SAMPLE,[{'source':{'id':'B','locator':'L1'},'product_kinds':['report'],'scope':'unclear'}]);self.assertEqual((s['tp'],s['fp'],s['fn']),(0,1,1))
    def test_error_counts_not_dropped(self):
        r=summary([{'status':'error','expected':SAMPLE['expected'],'seconds':1,'scope_total':0,'group':'explicit'}]);self.assertEqual((r['errors'],r['fn_including_errors'],r['review_gate']),(1,1,'not_eligible'))
    def test_empty_prediction_precision_undefined(self):
        s=summary([{'status':'ok','tp':0,'fp':0,'fn':1,'scope_total':0,'scope_correct':0,'exact':False,'seconds':1,'group':'explicit'}]);self.assertIsNone(s['precision'])
    def test_negative_false_positive_gate(self):
        r={'status':'ok','tp':100,'fp':1,'fn':0,'scope_total':0,'scope_correct':0,'exact':False,'seconds':1,'group':'negative'};self.assertEqual(summary([r])['review_gate'],'not_eligible')
    def test_pass_means_human_review_only(self):
        r={'status':'ok','tp':1,'fp':0,'fn':0,'scope_total':0,'scope_correct':0,'exact':True,'seconds':1,'group':'explicit'};self.assertEqual(summary([r])['review_gate'],'eligible_for_human_review_only')
    def test_scope_conflict(self):
        s={**SAMPLE,'scope_labels':[['A','L1','direct_candidate']]};r={'source':{'id':'A','locator':'L1'},'product_kinds':['report'],'scope':'direct_candidate'};self.assertEqual(score_case(s,[r,{**r,'scope':'unclear'}])['scope_correct'],0)
    def test_retrieval_multiple(self):self.assertEqual(retrieval_score(['A','B'],['C','A','B'])['recall3'],1)
    def test_retrieval_none(self):self.assertTrue(retrieval_score([],['A'])['no_gold_returned'])
    def test_retrieval_no_hit(self):self.assertEqual(retrieval_score(['A'],['B'])['reciprocal_rank'],0)
    def test_preflight_blocked(self):
        with patch('model_eval.LocalAI._http',side_effect=ConnectionRefusedError('test')):self.assertFalse(preflight()['server_reachable'])
    def test_blocked_model_not_scored(self):
        with patch('model_eval.EvalCaseAI.check',side_effect=ConnectionRefusedError('test')):r=evaluate('qwen3.5:4b');self.assertEqual((r['status'],r['runs']),('blocked',[]))
    def test_repeat_range(self):
        with self.assertRaises(ValueError):evaluate(repeat=0)

if __name__=='__main__':unittest.main()
