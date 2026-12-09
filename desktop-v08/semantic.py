"""Optional bounded local semantic retrieval; no remote embeddings, no model downloads."""
from math import isfinite,sqrt
from core import LocalAI,clean
from reasoning import rank_refs,key,split_refs

class LocalEmbedding(LocalAI):
    def __init__(self,model='qwen3-embedding:0.6b',timeout=180,transport=None):
        super().__init__(model,timeout,transport);self._vectors={};self._digest=None
    def embed(self,texts):
        m=self.check();fingerprint=m.get('digest')
        if not fingerprint:raise ValueError('Chưa xác định được phiên bản model embedding')
        if fingerprint!=self._digest:self._vectors.clear();self._digest=fingerprint
        result=[]
        for start in range(0,len(texts),16):
            batch=texts[start:start+16];missing=list(dict.fromkeys(x for x in batch if x not in self._vectors))
            if missing:
                raw=self.transport('/api/embed',{'model':self.model,'input':missing,'truncate':False,'keep_alive':0});vectors=raw.get('embeddings')
                if not isinstance(vectors,list) or len(vectors)!=len(missing):raise ValueError('Sai số lượng vector')
                for t,v in zip(missing,vectors):
                    if not isinstance(v,list) or not 1<=len(v)<=8192 or not all(isinstance(x,(int,float)) and not isinstance(x,bool) and isfinite(x) for x in v):raise ValueError('Vector không hợp lệ')
                    scale=sqrt(sum(x*x for x in v))
                    if not isfinite(scale) or scale==0:raise ValueError('Vector rỗng/không hữu hạn')
                    self._vectors[t]=[x/scale for x in v]
            result.extend(self._vectors[t] for t in batch)
        if len({len(v) for v in result})>1:raise ValueError('Kích thước vector không đồng nhất')
        return result
    def retrieve(self,query,refs,limit=5):
        if not clean(query) or not refs:return []
        chunks=list(split_refs(refs,1000))
        if len(chunks)>300:raise ValueError('Kho tra cứu ngữ nghĩa thử nghiệm quá 300 đoạn; dùng lọc từ khóa hoặc chia hồ sơ')
        vectors=self.embed(['Instruct: Retrieve relevant Vietnamese administrative passages.\nQuery: '+query]+[r['quote'] for r in chunks]);q=vectors[0]
        sem=sorted(zip(chunks,vectors[1:]),key=lambda x:-sum(a*b for a,b in zip(q,x[1])))
        # Reciprocal rank fusion: never equate similarity to evidence validity.
        scores={};records={}
        for ranked in ([x[0] for x in sem[:limit*3]],rank_refs(query,chunks,limit*3)):
            for i,r in enumerate(ranked):
                k=key(r);records[k]=r;scores[k]=scores.get(k,0)+1/(60+i+1)
        return [{**records[k],'score':round(scores[k],7)} for k in sorted(scores,key=lambda k:-scores[k])[:limit]]
