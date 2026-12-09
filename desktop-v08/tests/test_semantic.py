import unittest
from semantic import LocalEmbedding
class EmbeddingTests(unittest.TestCase):
    def make(self,vec=None):
        calls=[]
        def mock(path,body=None):
            if path=='/api/tags':return {'models':[{'name':'local:embed','digest':'synthetic-digest'}]}
            if path=='/api/show':return {'model_info':{}}
            if path=='/api/embed':
                calls.append(body);return {'embeddings':[vec if vec is not None else ([1,0] if 'khảo sát' in x else [0,1]) for x in body['input']]}
        return LocalEmbedding('local:embed',transport=mock),calls
    def refs(self):return [{'id':'A','version':1,'locator':'L1','quote':'Kết quả khảo sát'},{'id':'B','version':1,'locator':'L1','quote':'Lịch họp'}]
    def test_ranking(self):
        e,c=self.make();self.assertEqual(e.retrieve('khảo sát',self.refs())[0]['id'],'A');self.assertFalse(c[0]['truncate'])
    def test_cache(self):
        e,c=self.make();e.embed(['khảo sát']);e.embed(['khảo sát']);self.assertEqual(len(c),1)
    def test_zero_vector(self):
        e,_=self.make([0,0]);self.assertRaises(ValueError,e.embed,['a'])
    def test_bad_vector(self):
        e,_=self.make([float('nan'),1]);self.assertRaises(ValueError,e.embed,['a'])
    def test_empty_query(self):
        e,c=self.make();self.assertEqual(e.retrieve('',self.refs()),[]);self.assertFalse(c)
