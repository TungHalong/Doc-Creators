import unittest,json
from unittest.mock import patch
from model_eval import EvalCaseAI
from writing_eval import evaluate,blind_packet

class WritingTests(unittest.TestCase):
    def adapter(self,invalid=False):
        self.calls=[]
        def t(path,body=None):
            if path=='/api/tags':return {'models':[{'name':'qwen3.5:4b','digest':'mock-digest'}]}
            if path=='/api/show':return {}
            self.calls.append(body);facts=json.loads(body['messages'][1]['content'])['facts'];paragraphs=[{'text':x,'task_ids':[i]} for i,x in facts.items()]
            if invalid:paragraphs[0]['text']+='9999'
            return {'message':{'content':json.dumps({'paragraphs':paragraphs},ensure_ascii=False)}}
        return EvalCaseAI('qwen3.5:4b',transport=t)
    def test_eight_cases(self):
        r=evaluate('qwen3.5:4b',ai=self.adapter());self.assertEqual(r['summary']['automatic_guard_passed'],8);self.assertEqual(r['summary']['human_scored'],0)
    def test_guard_failure_not_human_score(self):
        r=evaluate('qwen3.5:4b',ai=self.adapter(True));self.assertEqual(r['summary']['automatic_guard_failed'],8);self.assertTrue(all(x['manual_score'] is None for x in r['cases']))
    def test_no_gold_prompt(self):
        evaluate('qwen3.5:4b',ai=self.adapter());self.assertTrue(all('required' not in json.loads(x['messages'][1]['content']) and 'rubric' not in json.loads(x['messages'][1]['content']) for x in self.calls))
    def test_blind_packet(self):
        p,k=blind_packet(evaluate('qwen3.5:4b',ai=self.adapter()));self.assertNotIn('model',p);self.assertNotIn('qwen3.5',json.dumps(p));self.assertEqual(k['model'],'qwen3.5:4b');self.assertTrue(all(v is None for x in p['items'] for v in x['scores'].values()))
    def test_blocked(self):
        with patch('writing_eval.EvalCaseAI.check',side_effect=ConnectionRefusedError('test')):r=evaluate('qwen3.5:4b');self.assertEqual((r['status'],r['cases']),('blocked',[]))
    def test_cannot_blind_blocked(self):
        with self.assertRaises(ValueError):blind_packet({'status':'blocked'})
