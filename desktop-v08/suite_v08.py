"""V0.8: reviewed case-scoped retrieval, linked skills and atomic draft dossiers.
No executable rules, legal inference, automatic issuance or remote API calls.
"""
from __future__ import annotations
import copy, json, math, re, tempfile, uuid, os
from collections import Counter
from decimal import Decimal
from pathlib import Path
from core import clean, norm, tokens, digest, hash_bytes, valid_date
from skill_factory import field_value, number, compute, object_path, generate, KINDS
from multi_review import product_rows

MAX_NODES=40
MAX_REFS=30000
TYPES={'text','integer','decimal','date','boolean'}
NAME=re.compile(r'[A-Za-z][A-Za-z0-9_]{0,63}\Z')

def name(s):
    if not isinstance(s,str) or not NAME.fullmatch(s):raise ValueError('Invalid identifier: '+str(s))
    return s

def label(s):return norm(s).replace('_',' ')
def pin(s):return {k:s[k] for k in ('id','version','digest')}
def jsonval(v):return ('0' if not v else format(v.normalize(),'f')) if isinstance(v,Decimal) else v
def canonical_field(f,v):return jsonval(field_value(f,v))
def schema(k,t,lab,required=True,nonnegative=False):return {'id':k,'type':t,'label':lab,'required':required,'nonnegative':nonnegative}

def checked_case(ws,case,as_of):
    if not valid_date(as_of):raise ValueError('Invalid as-of date')
    c=ws.get('case',case); refs=[];ids=set()
    if ws.regenerate_check(case):raise ValueError('Case source versions changed')
    for p in c['sources']:
        s=ws.get('source',p['id'])
        if pin(s)!=p or s['id'] in ids or not ws.source_ok(s,as_of):raise ValueError('Source not current/approved: '+p['id'])
        obj=(ws.root/s['object']).resolve()
        if not obj.is_relative_to(ws.root/'objects') or not obj.is_file() or hash_bytes(obj.read_bytes())!=s['sha256']:raise ValueError('Original source changed')
        ids.add(s['id'])
        refs.extend({'id':s['id'],'version':s['version'],'locator':r['locator'],'quote':r['text'],'role':s['role'],'document_number':s['document_number'],'digest':s['digest']} for r in s['segments'])
        if len(refs)>MAX_REFS:raise ValueError('Too many passages; split case')
    return c,refs

def anchor(r):return (r['id'],r['version'],r['locator'])

def rag_search(ws,case,as_of,query,limit=12,roles=('reference','incoming','facts'),embedding=None):
    """BM25 exact-anchored retrieval. Optional local hybrid rank; never a legal conclusion."""
    c,all_refs=checked_case(ws,case,as_of)
    if type(limit) is not int or not 1<=limit<=50:raise ValueError('Invalid limit')
    if not set(roles)<= {'reference','incoming','facts'}:raise ValueError('Invalid roles')
    if not isinstance(query,str) or len(query)>4000:raise ValueError('Query too long')
    q=tokens(query);refs=[r for r in all_refs if r['role'] in roles]; hits=[]
    if not q or not refs:return []
    bags=[Counter(re.findall(r'\w+',norm(r['quote']))) for r in refs]
    avg=max(1,sum(sum(b.values()) for b in bags)/len(bags));df=Counter(t for b in bags for t in b if t in q)
    for r,b in zip(refs,bags):
        dl=sum(b.values()); score=sum(math.log(1+(len(bags)-df[t]+.5)/(df[t]+.5))*b[t]*2.2/(b[t]+1.2*(.25+.75*dl/avg)) for t in q if b[t])
        if score:hits.append({**r,'score':round(score,8),'retrieval':'bm25'})
    hits.sort(key=lambda r:(-r['score'],anchor(r)))
    if embedding is not None:
        # Limit model context to a deterministic case-local shortlist. Semantic retrieval is optional.
        candidates=hits[:min(100,limit*5)]
        if not candidates:return []
        semantic=embedding.retrieve(query,candidates,limit=limit*2)
        originals={anchor(r):r for r in candidates};scores={}
        for ranked in (candidates,semantic):
            seen=set()
            for i,r in enumerate(ranked):
                a=anchor(r)
                if a not in originals or r['quote'] not in originals[a]['quote']:raise ValueError('Untrusted retrieval result')
                if a not in seen:scores[a]=scores.get(a,0)+1/(61+i);seen.add(a)
        hits=[{**originals[a],'score':round(scores[a],8),'retrieval':'hybrid_shortlist'} for a in sorted(scores,key=lambda a:(-scores[a],a))]
    if ws.get('case',case)['digest']!=c['digest'] or ws.regenerate_check(case):raise ValueError('Case changed during search')
    return hits[:limit]

def verify_citation(ws,case,as_of,ref):
    _,refs=checked_case(ws,case,as_of)
    for r in refs:
        if anchor(r)==anchor(ref) and clean(ref.get('quote')) and ref['quote'] in r['quote'] and ('document_number' not in ref or r['document_number']==ref['document_number']) and ('digest' not in ref or r['digest']==ref['digest']):
            return {'verified':True,'exact_source':r,'applicability':'human_review_required'}
    return {'verified':False,'applicability':'not_verified'}

def active_skill(ws,id):
    s=ws.get('skill',id)
    if s['status']!='active' or s['profile']['format'] not in ('.docx','.xlsx'):raise ValueError('Skill not active/exportable: '+id)
    object_path(ws,s);return s

def propose_graph(ws,skill_ids):
    """Same normalized label AND type => candidate shared field; human approves meaning."""
    if not isinstance(skill_ids,list) or not 1<=len(skill_ids)<=MAX_NODES or len(set(skill_ids))!=len(skill_ids):raise ValueError('Choose distinct active skills')
    g={'nodes':{},'shared':{},'bindings':{},'rules':[]}
    for i,id in enumerate(skill_ids,1):
        s=active_skill(ws,id);alias='D'+str(i);g['nodes'][alias]={'skill':pin(s),'kind':s['profile']['kind']}
        counts=Counter((label(f['label']),f['type']) for f in s['profile']['fields'])
        for f in s['profile']['fields']:
            key=(label(f['label']),f['type']);k='F'+digest([*key,alias,f['id']] if counts[key]>1 else list(key))[:16]
            if k not in g['shared']:g['shared'][k]=schema(k,f['type'],f['label'],f['required'],f.get('nonnegative',False))
            else:
                g['shared'][k]['required'] |= f['required'];g['shared'][k]['nonnegative'] |= f.get('nonnegative',False)
            g['bindings'][alias+'.'+f['id']]={'shared':k}
    return g

def topo(deps):
    rem={k:set(v) for k,v in deps.items()};out=[]
    if any(v-set(rem) for v in rem.values()):raise ValueError('Missing dependency')
    while rem:
        ready=sorted(k for k,v in rem.items() if not v)
        if not ready:raise ValueError('Dependency cycle')
        for k in ready:out.append(k);rem.pop(k)
        for v in rem.values():v.difference_update(ready)
    return out

def graph_contract(ws,g):
    if not isinstance(g,dict) or set(g)!={'nodes','shared','bindings','rules'}:raise ValueError('Invalid graph sections')
    nodes,shared,bindings,rules=(g[k] for k in ('nodes','shared','bindings','rules'))
    if not all(isinstance(x,dict) for x in (nodes,shared,bindings)) or not 1<=len(nodes)<=MAX_NODES or len(shared)>1000 or not isinstance(rules,list) or len(rules)>200:raise ValueError('Graph limit exceeded')
    skills={};fields={};outs={};deps={}
    for a,p in nodes.items():
        name(a);s=active_skill(ws,p['skill']['id'])
        if p['skill']!=pin(s) or p['kind']!=s['profile']['kind'] or set(p)!={'skill','kind'}:raise ValueError('Stale skill pin: '+a)
        skills[a]=s;deps[a]=set();fields.update({a+'.'+f['id']:f for f in s['profile']['fields']});outs[a]={f['id']:f['type'] for f in s['profile']['fields']}
        outs[a].update({'calc:'+r['target']:'decimal' for r in s['profile']['rules']})
    for k,f in shared.items():
        name(k)
        if set(f)!={'id','type','label','required','nonnegative'} or f['id']!=k or f['type'] not in TYPES or not clean(f['label']) or type(f['required']) is not bool or type(f['nonnegative']) is not bool or (f['nonnegative'] and f['type'] not in ('integer','decimal')):raise ValueError('Invalid shared field '+k)
    if set(bindings)-set(fields):raise ValueError('Unknown destination field')
    if any(f['required'] and k not in bindings for k,f in fields.items()):raise ValueError('Required binding missing')
    def compatible(a,b):return a==b or a=='integer' and b=='decimal'
    for dest,b in bindings.items():
        f=fields[dest];a=dest.split('.',1)[0]
        if not isinstance(b,dict):raise ValueError('Invalid binding')
        if set(b)=={'shared'}:
            if b['shared'] not in shared or not compatible(shared[b['shared']]['type'],f['type']):raise ValueError('Shared field type mismatch')
        elif set(b)=={'node','field'}:
            u,key=b['node'],b['field']
            if u not in outs or key not in outs[u] or not compatible(outs[u][key],f['type']):raise ValueError('Linked field type mismatch')
            deps[a].add(u)
        elif set(b)=={'matrix'}:
            if f['type']!='text' or b['matrix']!=nodes[a]['kind'] or b['matrix'] not in ('report','plan','submission','reply','comment','clarify'):raise ValueError('Matrix binding requires matching text/product')
        else:raise ValueError('Unknown binding')
    derived={};conditions=[];rd={k:set() for k in shared}
    for r in rules:
        if not isinstance(r,dict):raise ValueError('Invalid rule')
        op=r.get('op');args=r.get('args')
        if not isinstance(args,list) or len(args)!=2 or not all(isinstance(k,str) and k in shared for k in args):raise ValueError('Rules require two shared field references')
        types=[shared[k]['type'] for k in args]
        if op in ('add','sub','mul','div'):
            t=r.get('target')
            if set(r)!={'op','target','args'} or t not in shared or t in derived or any(x not in ('integer','decimal') for x in types+[shared[t]['type']]):raise ValueError('Invalid arithmetic rule')
            derived[t]=r;rd[t].update(args)
        elif op in ('le','lt','eq','ge','gt'):
            if set(r)!={'op','args'} or not (types[0]==types[1] or set(types)<= {'integer','decimal'}) or (op!='eq' and any(t not in ('integer','decimal','date') for t in types)):raise ValueError('Invalid comparison rule')
            conditions.append(r)
        else:raise ValueError('Unsupported rule operation')
    return skills,fields,topo(deps),derived,topo(rd),conditions

def calculate(ws,g,values,matrix_text=None):
    skills,fields,order,derived,rorder,conditions=graph_contract(ws,g)
    if not isinstance(values,dict) or set(values)-set(g['shared']) or set(values)&set(derived):raise ValueError('Unknown or derived input field')
    resolved={};matrix_text=matrix_text or {}
    for k in rorder:
        f=g['shared'][k]
        if k in derived:
            r=derived[k];a,b=(number(resolved[x]) for x in r['args']);op=r['op']
            if op=='div' and not b:raise ValueError('Division by zero')
            v={'add':lambda:a+b,'sub':lambda:a-b,'mul':lambda:a*b,'div':lambda:a/b}[op]()
        else:v=values.get(k)
        resolved[k]=field_value(f,v)
    for r in conditions:
        a,b=(resolved[k] for k in r['args'])
        if a is None or b is None:raise ValueError('Missing comparison input')
        if not {'le':lambda:a<=b,'lt':lambda:a<b,'eq':lambda:a==b,'ge':lambda:a>=b,'gt':lambda:a>b}[r['op']]():raise ValueError('Comparison rule failed: '+str(r))
    outputs={};inputs={}
    for a in order:
        p=skills[a]['profile'];v={}
        for f in p['fields']:
            dest=a+'.'+f['id'];b=g['bindings'].get(dest)
            if b is None:continue
            if 'shared' in b:x=resolved[b['shared']]
            elif 'node' in b:x=outputs[b['node']][b['field']]
            else:
                if b['matrix'] not in matrix_text:raise ValueError('Reviewed matrix content missing')
                x=matrix_text[b['matrix']]
            v[f['id']]=jsonval(x)
        vals,calc=compute(p,v);inputs[a]={k:jsonval(x) for k,x in vals.items()};outputs[a]={**vals,**{'calc:'+k:x for k,x in calc.items()}}
    return {'shared':{k:jsonval(v) for k,v in resolved.items()},'inputs':inputs,'outputs':{a:{k:jsonval(v) for k,v in x.items()} for a,x in outputs.items()},'order':order}

def graph_diff(old,new):
    return {s:{'added':sorted(set(new[s])-set(old[s])),'removed':sorted(set(old[s])-set(new[s])),'changed':sorted(k for k in set(old[s])&set(new[s]) if old[s][k]!=new[s][k])} for s in ('nodes','shared','bindings')} | {'rules_changed':old['rules']!=new['rules']}

def verify_graph_tests(ws,g,tests):
    if not isinstance(tests,list) or not 1<=len(tests)<=100:raise ValueError('Independent expected-value test required')
    evidence=[];passed_case=False;checked_derived=set();checked_links=set()
    needed_derived={r['target'] for r in g['rules'] if 'target' in r};needed_links={k for k,b in g['bindings'].items() if 'shared' not in b}
    for t in tests:
        if set(t)-{'values','matrix_text','expected','expected_outputs','reject'} or type(t.get('reject',False)) is not bool:raise ValueError('Invalid test')
        rejected=False
        try:r=calculate(ws,g,t['values'],t.get('matrix_text'))
        except (ValueError,TypeError,ArithmeticError):rejected=True
        if t.get('reject',False):ok=rejected
        else:
            expected=t.get('expected',{});outputs=t.get('expected_outputs',{});ok=not rejected and isinstance(expected,dict) and isinstance(outputs,dict) and bool(expected or outputs) and all(k in r['shared'] and r['shared'][k]==v for k,v in expected.items()) and all('.' in k and k.split('.',1)[0] in r['inputs'] and k.split('.',1)[1] in r['inputs'][k.split('.',1)[0]] and r['inputs'][k.split('.',1)[0]][k.split('.',1)[1]]==v for k,v in outputs.items());passed_case |= bool(ok)
            if ok:checked_derived.update(expected);checked_links.update(outputs)
        evidence.append(bool(ok))
    if not all(evidence) or not passed_case or not needed_derived<=checked_derived or not needed_links<=checked_links:raise ValueError('Graph tests failed or lack expected values for calculated/linked fields')
    return evidence

def save_graph(ws,id,g,tests,reviewer,*,approved=False,expected_version=None):
    name(id)
    if not approved or not clean(reviewer):raise ValueError('Explicit approval required')
    graph_contract(ws,g);result=verify_graph_tests(ws,g,tests)
    try:old=ws.get('bundle','B_'+id)
    except KeyError:old=None
    if (old['version'] if old else None)!=expected_version:raise ValueError('Graph version changed; reopen')
    payload={'status':'active_bundle','graph':g,'tests':tests,'test_results':result,'changes':graph_diff(old['graph'],g) if old else None}
    return ws.put('bundle','B_'+id,payload,reviewer)

def get_graph(ws,id):
    name(id);s=ws.get('bundle','B_'+id)
    if s['status']!='active_bundle':raise ValueError('Bundle graph not active')
    graph_contract(ws,s['graph']);return s

def revoke_graph(ws,id,reviewer,*,confirmed=False):
    if not confirmed or not clean(reviewer):raise ValueError('Explicit approval required')
    name(id);s=ws.get('bundle','B_'+id);p={k:v for k,v in s.items() if k not in ('id','version','digest','reviewer')};p['status']='revoked_bundle';return ws.put('bundle',s['id'],p,reviewer)

def candidates_from_refs(g,refs,include_derived=False):
    derived={r['target'] for r in g['rules'] if 'target' in r};out={}
    facts=[r for r in refs if r['role']=='facts'];byloc={(r['id'],r['locator']):r for r in facts}
    from openpyxl.utils.cell import column_index_from_string,get_column_letter
    for k,f in g['shared'].items():
        if k in derived and not include_derived:continue
        matches=[]
        def add(raw,ev):
            try:
                if f['type']=='boolean':
                    if norm(raw) not in ('co','khong','true','false'):return
                    raw=norm(raw) in ('co','true')
                v=canonical_field(f,raw)
                if v is not None:matches.append({'value':v,'evidence':ev})
            except (ValueError,TypeError,ArithmeticError):pass
        for r in facts:
            left,sep,right=r['quote'].partition(':')
            if sep and label(left)==label(f['label']) and clean(right):add(clean(right),[r])
            if label(r['quote'].rstrip(':'))==label(f['label']):
                m=re.fullmatch(r'(.*!)([A-Z]{1,3})([1-9]\d*)',r['locator'])
                if m:
                    col=column_index_from_string(m[2]);n=byloc.get((r['id'],m[1]+get_column_letter(col+1)+m[3])) if col<16384 else None
                    if n:add(n['quote'],[r,n])
        unique={json.dumps(m['value'],ensure_ascii=False,sort_keys=True) for m in matches}
        out[k]={'status':'missing' if not unique else 'candidate' if len(unique)==1 else 'conflict','matches':matches[:100],'truncated':len(matches)>100}
    return out

def bundle_candidates(ws,id,case,as_of):
    s=get_graph(ws,id);c,refs=checked_case(ws,case,as_of);return {'graph':pin(s),'case':pin(c),'fields':candidates_from_refs(s['graph'],refs)}

def prepare_bundle(ws,id,case,as_of,entries,rows=()):
    s=get_graph(ws,id);g=s['graph'];c,refs=checked_case(ws,case,as_of);cand=candidates_from_refs(g,refs)
    if not isinstance(entries,dict) or set(entries)-set(cand):raise ValueError('Unknown or derived input')
    values={};provenance={}
    for k,e in entries.items():
        if not isinstance(e,dict) or set(e)-{'value','evidence','reason'} or 'value' not in e or not clean(e.get('reason')):raise ValueError('Each input requires reviewed value and reason')
        v=canonical_field(g['shared'][k],e['value']);matches=cand[k];ev=e.get('evidence',[])
        if not isinstance(ev,list):raise ValueError('Invalid evidence list')
        if matches['truncated']:raise ValueError('Too many candidate sources; narrow case before review')
        if ev:
            valid=[m for m in matches['matches'] if m['value']==v and m['evidence']==ev]
            if not valid:raise ValueError('Value/evidence does not match case candidate: '+k)
            status='source_linked_conflict_reviewed' if matches['status']=='conflict' else 'source_linked'
        else:
            if matches['status']!='missing':raise ValueError('Existing case evidence must be explicitly selected: '+k)
            status='manual_reviewed_not_source_verified'
        values[k]=v;provenance[k]={'status':status,'evidence':ev,'reason':e['reason']}
    texts={};matrix_trace={}
    for k in {b['matrix'] for b in g['bindings'].values() if 'matrix' in b}:
        subset=product_rows(ws,case,as_of,list(rows),k);texts[k]='\n'.join(str(i)+'. '+r['answer'] for i,r in enumerate(subset,1));matrix_trace[k]=subset
    result=calculate(ws,g,values,texts)
    derived={r['target'] for r in g['rules'] if 'target' in r}
    if derived:
        all_candidates=candidates_from_refs(g,refs,include_derived=True)
        for k in derived:
            if all_candidates[k]['truncated'] or any(m['value']!=result['shared'][k] for m in all_candidates[k]['matches']):raise ValueError('Calculated value conflicts with case facts: '+k)
    return {'graph':pin(s),'case':pin(c),'as_of':as_of,'provenance':provenance,'matrix':matrix_trace,'result':result,'status':'DRAFT_ONLY'}

def file_manifest(root):
    out={};size=0
    for p in sorted(root.rglob('*')):
        if p.is_symlink():raise ValueError('Symlink in dossier')
        if p.is_file() and p.relative_to(root).as_posix()!='bundle.json':
            size+=p.stat().st_size
            if len(out)>=1000 or size>250_000_000:raise ValueError('Dossier verification limit exceeded')
            out[p.relative_to(root).as_posix()]=hash_bytes(p.read_bytes())
    return out

def export_bundle(ws,id,case,as_of,entries,reviewer,*,confirmed=False,rows=()):
    if not confirmed or not clean(reviewer):raise ValueError('Explicit dossier review required')
    plan=prepare_bundle(ws,id,case,as_of,entries,rows);g=get_graph(ws,id)['graph'];parent=(ws.root/'cases'/case/'05-exports').resolve()
    if not parent.is_relative_to(ws.root/'cases') or not parent.is_dir():raise ValueError('Invalid dossier path')
    final=parent/('bundle_'+uuid.uuid4().hex)
    with tempfile.TemporaryDirectory(prefix='.bundle_',dir=parent) as tmp:
        tmp=Path(tmp);work=tmp/'package';work.mkdir()
        for a in plan['result']['order']:
            node=g['nodes'][a];skill=node['skill'];folder=generate(ws,skill['id'],skill['version'],plan['result']['inputs'][a],work,reviewer,confirmed=True)
            folder=folder.rename(work/(a+'_'+node['kind']))
            from format_v08 import compare_layout
            source=object_path(ws,active_skill(ws,skill['id']));draft=next(folder.glob('draft.*'));fmt=compare_layout(source,draft)
            (folder/'layout-check.json').write_text(json.dumps(fmt,ensure_ascii=False,indent=2),encoding='utf-8')
        if prepare_bundle(ws,id,case,as_of,entries,rows)!=plan:raise ValueError('Sources/skills changed during export')
        manifest={**plan,'reviewer':reviewer,'bindings':g['bindings'],'rules':g['rules'],'files':file_manifest(work),'warning':'Draft only. Human review of content, authority, classification and applicable format is required.'}
        (work/'bundle.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
        work.rename(final)
    return final

def verify_bundle(path):
    p=Path(path).resolve();m=p/'bundle.json'
    if not m.is_file() or m.is_symlink():raise ValueError('Missing dossier manifest')
    d=json.loads(m.read_text(encoding='utf-8'))
    return d.get('status')=='DRAFT_ONLY' and bool(d.get('files')) and d['files']==file_manifest(p)


def propose_rules(graph):
    """Narrow, explainable suggestions. No rule is inserted into an active graph automatically."""
    g=graph;by={}
    for k,f in g['shared'].items():by.setdefault(label(f['label']),[]).append((k,f['type']))
    def one(lab,types):
        a=by.get(lab,[]);return a[0][0] if len(a)==1 and a[0][1] in types else None
    out=[];numeric={'integer','decimal'}
    start,end=one('ngay bat dau',{'date'}),one('ngay ket thuc',{'date'})
    if start and end:out.append({'rule':{'op':'le','args':[start,end]},'reason':'Exact start/end date labels; confirm same period.'})
    received,finished,remaining=(one(x,numeric) for x in ('so luong tiep nhan','so luong da giai quyet','so luong con lai'))
    if received and finished:
        out.append({'rule':{'op':'le','args':[finished,received]},'reason':'Confirm same population and period; completed must not exceed received.'})
        if remaining:out.append({'rule':{'op':'sub','target':remaining,'args':[received,finished]},'reason':'Confirm same scope before computing remaining.'})
    return out


def graph_view(g):
    """An inert graph for UI/export; each edge records the exact binding."""
    return {'nodes':[{'id':k,'kind':'shared','label':v['label']} for k,v in g['shared'].items()]+[{'id':a,'kind':'document','label':n['kind'],'skill':n['skill']['id']} for a,n in g['nodes'].items()],
            'edges':[{'from':b.get('shared',b.get('node','matrix:'+str(b.get('matrix','')))),'to':dest.split('.',1)[0],'field':dest.split('.',1)[1],'binding':b} for dest,b in sorted(g['bindings'].items())]+[{'from':k,'to':r['target'],'kind':'calculation','op':r['op']} for r in g['rules'] if 'target' in r for k in r['args']]}


def propose_revision(ws,id):
    """Use previous approved bundle as a learning example; don't silently reuse changed mappings."""
    old=ws.get('bundle','B_'+name(id));g=old['graph'];aliases=list(g['nodes']);ids=[g['nodes'][a]['skill']['id'] for a in aliases]
    fresh=propose_graph(ws,ids);remap={a:aliases[i] for i,a in enumerate(fresh['nodes'])}
    fresh['nodes']={remap[a]:p for a,p in fresh['nodes'].items()}
    fresh['bindings']={remap[k.split('.',1)[0]]+'.'+k.split('.',1)[1]:b for k,b in fresh['bindings'].items()}
    reusable=[];changed=[]
    for dest,b in g['bindings'].items():
        if dest not in fresh['bindings']:changed.append(dest);continue
        alias,field=dest.split('.',1);a=ws.get('skill',g['nodes'][alias]['skill']['id'],g['nodes'][alias]['skill']['version']);n=active_skill(ws,g['nodes'][alias]['skill']['id']);oldf=next(f for f in a['profile']['fields'] if f['id']==field);newf=next(f for f in n['profile']['fields'] if f['id']==field)
        if {k:oldf[k] for k in ('type','label','required','nonnegative')}=={k:newf[k] for k in ('type','label','required','nonnegative')}:reusable.append({'destination':dest,'previous_binding':b,'status':'review_reuse_candidate'})
        else:changed.append(dest)
    return {'previous':pin(old),'proposed_graph':fresh,'changes':graph_diff(g,fresh),'review_reuse_candidates':reusable,'changed_or_removed_fields':changed,'prior_rules_for_review':g['rules'],'new_rule_suggestions':propose_rules(fresh),'status':'proposal_only'}


def propose_negative_tests(ws,g,base_values,matrix_text=None):
    """Derive negative test proposals from a validated synthetic input, never activate them automatically."""
    calculate(ws,g,base_values,matrix_text);out=[];derived={r['target'] for r in g['rules'] if 'target' in r}
    def add(k,v,drop=False):
        changed=copy.deepcopy(base_values)
        if drop:changed.pop(k,None)
        else:changed[k]=v
        out.append({'values':changed,'matrix_text':matrix_text or {},'reject':True})
    for k,f in g['shared'].items():
        if k in derived:add(k,0);continue
        if f['required']:add(k,None,True)
        add(k,{'text':42,'date':'2026-02-30','integer':'1.5','decimal':'not-a-number','boolean':'not-a-bool'}[f['type']])
        if f['nonnegative']:add(k,-1)
    add('__unknown__',1)
    return out[:100]
