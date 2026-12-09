"""Reviewed, versioned administrative registers and period-to-dossier links.

Single-user local prototype. No auto-issuance, inferred facts or executable rules.
The register kinds live in the existing version table and encrypted backup.
"""
from __future__ import annotations
import copy, json, re, tempfile, uuid
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal, localcontext
from pathlib import Path
from core import canon, digest, hash_bytes, clean, norm, now, valid_date, read_document
from secure_v08 import LocalWorkspace, check_import
from suite_v08 import pin, name, canonical_field, schema, TYPES, prepare_bundle, get_graph, checked_case, active_skill, label, verify_bundle
from skill_factory import number
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

MAX_ROWS=5000
REGISTER_KINDS={'register','register_row'}
RESERVED={'record_id','scope','event_date','version','status','reviewer','reason'}

@contextmanager
def transaction(ws):
    if ws.db.in_transaction:raise ValueError('Finish current transaction first')
    ws.db.execute('BEGIN IMMEDIATE')
    try:
        yield
        ws.db.commit()
    except BaseException:
        ws.db.rollback();raise

def latest_or_none(ws,kind,id):
    try:return ws.get(kind,id)
    except KeyError:return None

def write_version(ws,kind,id,payload,reviewer,expected):
    # Must hold the write lock; prevents stale edits and partial imports.
    if not ws.db.in_transaction or kind not in REGISTER_KINDS|{'source','case'} or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',id) or not clean(reviewer):raise ValueError('Invalid version write')
    old=latest_or_none(ws,kind,id);v=old['version'] if old else 0
    if type(expected) is not int or expected!=v:raise ValueError('Version changed; reload before editing')
    h=digest(payload);ws.db.execute('INSERT INTO versions VALUES(?,?,?,?,?,?,?)',(kind,id,v+1,canon(payload),h,reviewer,now()));ws._audit('register_version',{'kind':kind,'id':id,'version':v+1})
    return {'id':id,'version':v+1,'digest':h}

def single_line(v,label,maxlen=150):
    if not isinstance(v,str) or not v.strip() or len(v)>maxlen or any(c in v for c in '\r\n\t\x00'):raise ValueError('Invalid '+label)
    return v.strip()

def day(v):
    if not isinstance(v,str) or not valid_date(v):raise ValueError('Date must be YYYY-MM-DD')
    return v

def register_spec(spec):
    if not isinstance(spec,dict) or set(spec)!={'title','fields','metrics'}:raise ValueError('Expected title, fields, metrics')
    title=single_line(spec['title'],'title');fields=spec['fields'];metrics=spec['metrics']
    if not isinstance(fields,list) or not 1<=len(fields)<=50 or not isinstance(metrics,list) or not 1<=len(metrics)<=50:raise ValueError('Register schema size exceeded')
    out={};labels=set()
    for f in fields:
        if not isinstance(f,dict) or set(f)!={'id','type','label','required','nonnegative'}:raise ValueError('Invalid field schema')
        k=name(f['id']);lab=single_line(f['label'],'field label');t=f['type']
        if k in RESERVED or k in out or norm(lab) in labels or t not in TYPES or type(f['required']) is not bool or type(f['nonnegative']) is not bool or f['nonnegative'] and t not in ('integer','decimal'):raise ValueError('Duplicate or invalid field '+k)
        labels.add(norm(lab));out[k]=schema(k,t,lab,f['required'],f['nonnegative'])
    used=set();rules=[]
    for m in metrics:
        if not isinstance(m,dict) or m.get('op') not in ('count','sum','count_equals'):raise ValueError('Invalid metric')
        op=m['op'];expected={'label','op'}|({'field'} if op!='count' else set())|({'equals'} if op=='count_equals' else set())
        if set(m)!=expected:raise ValueError('Invalid metric arguments')
        lab=single_line(m['label'],'metric label')
        if ':' in lab or norm(lab) in used:raise ValueError('Metric labels must be unique and contain no colon')
        used.add(norm(lab));r={**m,'label':lab}
        if op!='count':
            if m['field'] not in out:raise ValueError('Unknown metric field')
            f=out[m['field']]
            if op=='sum' and f['type'] not in ('integer','decimal'):raise ValueError('Sum needs numeric field')
            if op=='count_equals':
                r['equals']=canonical_field(f,m['equals'])
                if r['equals'] is None:raise ValueError('Missing is not a value')
        rules.append(r)
    return {'title':title,'fields':list(out.values()),'metrics':rules}

def save_register(ws,id,spec,reviewer,*,expected_version=0,confirmed=False):
    if not confirmed:raise ValueError('Review register schema and metric meaning first')
    name(id);s=register_spec(spec)
    with transaction(ws):
        old=latest_or_none(ws,'register',id)
        # Schema changes require an explicit new register/migration; do not reinterpret history.
        if old and old['spec']['fields']!=s['fields'] and register_rows(ws,id,include_void=True):raise ValueError('Existing records: create a new register for changed field schema')
        return write_version(ws,'register',id,{'spec':s,'status':'active'},reviewer,expected_version)

def get_register(ws,id):
    r=ws.get('register',name(id))
    if r['status']!='active' or register_spec(r['spec'])!=r['spec']:raise ValueError('Register not valid')
    return r

def row_id(register,key):return 'RR'+digest([register,key])[:48]

def register_rows(ws,id,include_void=False):
    name(id)
    q='''SELECT v.id FROM versions v JOIN (SELECT id,MAX(version) AS ver FROM versions WHERE kind='register_row' GROUP BY id) z ON v.id=z.id AND v.version=z.ver WHERE v.kind='register_row' AND json_extract(v.payload,'$.register')=? ORDER BY v.id LIMIT ?'''
    rows=[ws.get('register_row',x[0]) for x in ws.db.execute(q,(id,MAX_ROWS+1))]
    if len(rows)>MAX_ROWS:raise ValueError('Register row limit exceeded')
    return sorted((r for r in rows if include_void or r['status']=='active'),key=lambda r:(r['event_date'],r['record_id']))

def values_for(r,values):
    fields={f['id']:f for f in r['spec']['fields']}
    if not isinstance(values,dict) or set(values)-set(fields):raise ValueError('Unknown register field')
    return {k:canonical_field(f,values.get(k)) for k,f in fields.items()}

def original_path(ws,obj,sha):
    p=(ws.root/obj).resolve()
    if not p.is_relative_to(ws.root/'objects') or not p.is_file() or hash_bytes(p.read_bytes())!=sha:raise ValueError('Original input changed')
    return p

def check_origin(ws,origin,as_of,verified_objects=None):
    kind=origin['kind']
    if kind=='manual':return
    if kind=='xlsx':
        key=(origin['object'],origin['sha256'])
        if verified_objects is None or key not in verified_objects:
            original_path(ws,*key)
            if verified_objects is not None:verified_objects.add(key)
        return
    if kind!='bundle':raise ValueError('Unknown provenance')
    g=get_graph(ws,origin['bundle'])
    if pin(g)!=origin['graph']:raise ValueError('Origin bundle graph changed; review record again')
    c=ws.get('case',origin['case_id']);actual={p['id']:p for p in c['sources']}
    for p in origin['sources']:
        s=ws.get('source',p['id'])
        if actual.get(p['id'])!=p or pin(s)!=p or 'register_summary' in s or not LocalWorkspace.source_ok(ws,s,origin['as_of']):raise ValueError('Origin case source changed; review record again')
        original_path(ws,s['object'],s['sha256'])
    if as_of<origin['as_of']:raise ValueError('Record was reviewed after report cutoff')

def row_payload(ws,r,key,scope,event_date,values,reason,origin):
    key=single_line(key,'record id',80);scope=single_line(scope,'scope',100);day(event_date);reason=single_line(reason,'review reason',500)
    check_origin(ws,origin,'9999-12-31')
    return {'register':r['id'],'field_schema':digest(r['spec']['fields']),'record_id':key,'scope':scope,'event_date':event_date,'values':values_for(r,values),'reason':reason,'origin':origin,'status':'active',**({'object':origin['object'],'sha256':origin['sha256']} if origin['kind']=='xlsx' else {})}

def _save_row(ws,r,p,reviewer,expected,*,capacity_checked=False):
    id=row_id(r['id'],p['record_id']);old=latest_or_none(ws,'register_row',id)
    if old and (old['register']!=r['id'] or old['record_id']!=p['record_id']):raise ValueError('Record key collision')
    if old and old['status']=='void':raise ValueError('Voided record cannot be reused; choose a new key')
    if not old and not capacity_checked and len(register_rows(ws,r['id'],True))>=MAX_ROWS:raise ValueError('Register capacity exceeded')
    return write_version(ws,'register_row',id,p,reviewer,expected)

def save_record(ws,register,key,scope,event_date,values,reason,reviewer,*,expected_version=0,confirmed=False):
    if not confirmed:raise ValueError('Explicit record review required')
    with transaction(ws):
        r=get_register(ws,register);p=row_payload(ws,r,key,scope,event_date,values,reason,{'kind':'manual','verification':'reviewer_confirmed_not_source_verified'})
        return _save_row(ws,r,p,reviewer,expected_version)

def record_from_bundle(ws,register,key,scope,event_date,bundle,case,as_of,entries,rows,mapping,reason,reviewer,*,expected_version=0,confirmed=False):
    if not confirmed:raise ValueError('Explicit mapping and data review required')
    with transaction(ws):
        r=get_register(ws,register);c,_=checked_case(ws,case,as_of)
        # Prevent register -> bundle -> same/other register cycles in this prototype.
        if any('register_summary' in ws.get('source',p['id']) for p in c['sources']):raise ValueError('Cannot feed a derived register report back into a register')
        b=prepare_bundle(ws,bundle,case,as_of,entries,rows);available=dict(b['result']['shared'])
        for alias,outputs in b['result']['outputs'].items():
            available.update({alias+'.'+key:value for key,value in outputs.items()})
        if not isinstance(mapping,dict) or set(mapping)-{f['id'] for f in r['spec']['fields']} or not all(isinstance(k,str) and k in available for k in mapping.values()):raise ValueError('Invalid register-to-bundle field map')
        values={k:available[v] for k,v in mapping.items()}
        origin={'kind':'bundle','bundle':bundle,'graph':b['graph'],'case_id':case,'sources':c['sources'],'as_of':as_of,'mapping':mapping,'prepared_digest':digest(b),'input_provenance':b['provenance'],'matrix_trace_digest':digest(b['matrix']),'verification':'reviewer_confirmed_bundle_inputs'}
        p=row_payload(ws,r,key,scope,event_date,values,reason,origin)
        return _save_row(ws,r,p,reviewer,expected_version)

def void_record(ws,register,key,reason,reviewer,*,expected_version,confirmed=False):
    if not confirmed:raise ValueError('Explicit void review required')
    with transaction(ws):
        r=get_register(ws,register);old=ws.get('register_row',row_id(register,key))
        if old['status']!='active':raise ValueError('Already void')
        p={k:v for k,v in old.items() if k not in ('id','version','digest','reviewer')};p['status']='void';p['void_reason']=single_line(reason,'void reason',500)
        return write_version(ws,'register_row',old['id'],p,reviewer,expected_version)

def excel_value(v):
    if isinstance(v,datetime):
        if v.time()!=datetime.min.time():raise ValueError('Date column contains a time')
        return v.date().isoformat()
    if isinstance(v,date):return v.isoformat()
    return v

def preview_xlsx(ws,register,path,sheet,mapping=None):
    r=get_register(ws,register);p=check_import(path)
    if p.suffix.lower()!='.xlsx':raise ValueError('Only XLSX register import is supported')
    h=hash_bytes(p.read_bytes());book=load_workbook(p,read_only=True,data_only=False,keep_links=False)
    try:
        sh=book[sheet];fields=r['spec']['fields'];keys=['record_id','scope','event_date']+[f['id'] for f in fields]
        if (sh.max_row or 0)>MAX_ROWS+1 or (sh.max_column or 0)>100:raise ValueError('Import size limit exceeded')
        it=sh.iter_rows();head=next(it,None)
        if head is None:raise ValueError('Missing header row')
        cols={}
        for i,c in enumerate(head):
            if c.data_type=='f':raise ValueError('Formula header rejected')
            if c.value is None:continue
            lab=norm(c.value)
            if lab in cols:raise ValueError('Duplicate Excel header')
            cols[lab]=i
        if mapping is None:
            choices={f['id']:f['label'] for f in fields};mapping={}
            for k in keys:
                candidates={v for v in (norm(k),norm(choices.get(k,k)),label(k)) if v in cols}
                if len(candidates)!=1:raise ValueError('Header missing or ambiguous; provide explicit mapping: '+k)
                mapping[k]=next(iter(candidates))
        if not isinstance(mapping,dict) or set(mapping)!=set(keys) or len({norm(v) for v in mapping.values()})!=len(keys) or not all(isinstance(v,str) and norm(v) in cols for v in mapping.values()):raise ValueError('Map every key to a distinct header')
        result=[];seen=set();origin={'kind':'xlsx','sha256':h,'object':'objects/'+h[:2]+'/'+h+'.xlsx','sheet':sheet,'mapping':mapping}
        for n,cells in enumerate(it,2):
            if n>MAX_ROWS+1:raise ValueError('Import size limit exceeded')
            if all(c.value is None for c in cells):continue
            vals={}
            for k,l in mapping.items():
                col=cols[norm(l)];c=cells[col] if col<len(cells) else None
                if c is not None and c.data_type in ('f','e'):raise ValueError('Formula/error cells need separately verified values: row '+str(n))
                vals[k]=excel_value(c.value) if c is not None else None
            k=single_line(vals.pop('record_id'),'record id',80);scope=single_line(vals.pop('scope'),'scope',100);dt=day(vals.pop('event_date'))
            if k in seen or latest_or_none(ws,'register_row',row_id(register,k)):raise ValueError('Duplicate record key: '+k)
            seen.add(k);result.append({'record_id':k,'scope':scope,'event_date':dt,'values':values_for(r,vals),'origin':{**origin,'row':n}})
        if not result:raise ValueError('No records found')
        if hash_bytes(p.read_bytes())!=h:raise ValueError('Excel changed during preview')
        return {'register':pin(r),'sha256':h,'sheet':sheet,'mapping':mapping,'rows':result}
    finally:book.close()

def store_object(ws,data,suffix):
    h=hash_bytes(data);p=ws.root/'objects'/h[:2]/(h+suffix);p.parent.mkdir(parents=True,exist_ok=True)
    if not p.resolve().is_relative_to(ws.root/'objects') or p.is_symlink():raise ValueError('Unsafe object path')
    if not p.exists():
        try:
            with p.open('xb') as f:f.write(data)
        except FileExistsError:pass
    if hash_bytes(p.read_bytes())!=h:raise ValueError('Object hash mismatch')
    return str(p.relative_to(ws.root))

def import_xlsx(ws,register,path,preview,reason,reviewer,*,confirmed=False):
    if not confirmed:raise ValueError('Review all rows before import')
    with transaction(ws):
        current=preview_xlsx(ws,register,path,preview['sheet'],preview['mapping'])
        if current!=preview:raise ValueError('Import preview changed')
        data=Path(path).read_bytes()
        if hash_bytes(data)!=preview['sha256']:raise ValueError('Excel changed')
        store_object(ws,data,'.xlsx');r=get_register(ws,register)
        if len(register_rows(ws,register,True))+len(preview['rows'])>MAX_ROWS:raise ValueError('Register capacity exceeded')
        results=[]
        for x in preview['rows']:
            p=row_payload(ws,r,x['record_id'],x['scope'],x['event_date'],x['values'],reason,x['origin'])
            results.append(_save_row(ws,r,p,reviewer,0,capacity_checked=True))
        return results

def period_report(ws,register,scope,start,end,as_of,*,confirm_empty=False):
    r=get_register(ws,register);scope=single_line(scope,'scope',100)
    if not day(start)<=day(end)<=day(as_of):raise ValueError('Invalid reporting period/cutoff')
    rows=[x for x in register_rows(ws,register) if x['scope']==scope and start<=x['event_date']<=end]
    verified_objects=set()
    for x in rows:
        if x['field_schema']!=digest(r['spec']['fields']) or values_for(r,x['values'])!=x['values']:raise ValueError('Record schema changed')
        check_origin(ws,x['origin'],as_of,verified_objects)
    metrics={}
    for m in r['spec']['metrics']:
        if m['op']=='count':v=len(rows)
        else:
            vs=[x['values'][m['field']] for x in rows]
            if any(x is None for x in vs):raise ValueError('Missing metric value: '+m['label'])
            if m['op']=='sum':
                with localcontext() as ctx:
                    ctx.prec=100;v=format(sum((number(x) for x in vs),Decimal(0)),'f')
            else:v=sum(x==m['equals'] for x in vs)
        metrics[m['label']]=v
    return {'register':pin(r),'scope':scope,'start':start,'end':end,'as_of':as_of,'rows':[pin(x) for x in rows],'metrics':metrics,'state':'ready' if rows or confirm_empty else 'empty_requires_confirmation','empty_confirmed':not rows and bool(confirm_empty),'note':'Reviewed ledger values; not independent factual or legal verification.'}

def refresh_report(ws,report):
    return period_report(ws,report['register']['id'],report['scope'],report['start'],report['end'],report['as_of'],confirm_empty=report['empty_confirmed'])

def publish_report(ws,case,report,reviewer,*,confirmed=False):
    if not isinstance(ws,RegisterWorkspace):raise ValueError('Use RegisterWorkspace for derived source freshness')
    if not confirmed:raise ValueError('Confirm reporting scope, period and values')
    with transaction(ws):
        if report['state']!='ready' or refresh_report(ws,report)!=report:raise ValueError('Report is empty/unconfirmed or stale')
        c=ws.get('case',case);id='RG'+digest([case,report['register']['id'],report['scope'],report['start'],report['end']])[:32];old=latest_or_none(ws,'source',id)
        if old and 'register_summary' not in old:raise ValueError('Source identifier collision')
        # Only replace this exact derived source; never refresh unrelated pins silently.
        other=[]
        for p in c['sources']:
            if p['id']==id:continue
            s=ws.get('source',p['id'])
            if pin(s)!=p or not ws.source_ok(s,report['as_of']):raise ValueError('Other case source changed: '+p['id'])
            original_path(ws,s['object'],s['sha256']);other.append(p)
        lines=['REGISTER SUMMARY - REVIEWED DATA ONLY',f"Scope {report['scope']} | {report['start']} .. {report['end']}",f"Register snapshot {digest(report)}"]+[f'{k}: {v}' for k,v in report['metrics'].items()]
        data=('\n'.join(lines)+'\n').encode();obj=store_object(ws,data,'.txt');parsed=read_document(ws.root/obj)
        payload={**parsed,'filename':id+'.txt','object':obj,'document_number':'','effective_from':report['as_of'],'effective_to':'','status':'active','role':'facts','register_summary':copy.deepcopy(report),'target_case':case}
        source=write_version(ws,'source',id,payload,reviewer,old['version'] if old else 0)
        casepin=write_version(ws,'case',case,{'title':c['title'],'status':'draft','sources':other+[source]},reviewer,c['version'])
        return {'source':source,'case':casepin,'report':report}

class RegisterWorkspace(LocalWorkspace):
    register_links=True
    def import_source(self,path,id,*args,**kwargs):
        if re.fullmatch(r'RG[0-9a-f]{32}',id):raise ValueError('Register-derived source ID is reserved; republish from register')
        return super().import_source(path,id,*args,**kwargs)
    def source_ok(self,s,as_of):
        if not super().source_ok(s,as_of):return False
        if 'register_summary' not in s:return True
        try:
            r=s['register_summary'];c=self.get('case',s['target_case'])
            return r['state']=='ready' and pin(s) in c['sources'] and refresh_report(self,r)==r
        except (ValueError,KeyError,TypeError,OSError,ArithmeticError):return False
    def regenerate_check(self,id):
        changed=super().regenerate_check(id);c=self.get('case',id)
        for p in c['sources']:
            if p['id'] in changed:continue
            s=self.get('source',p['id'])
            if 'register_summary' in s and (s['target_case']!=id or not self.source_ok(s,s['register_summary']['as_of'])):changed.append(p['id'])
        return changed


def spreadsheet_value(field,value):
    # Keep exact numeric text when an Excel double could lose precision.
    if value is None or field['type'] not in ('integer','decimal'):return value
    n=number(value);d=n.as_tuple();digits=len(d.digits)
    if digits>15:return str(value)
    if field['type']=='integer' and abs(n)<Decimal('1e15'):return int(n)
    v=float(n)
    return v if Decimal(str(v))==n else str(value)


def export_register(ws,report,out):
    out=Path(out)
    if out.suffix.lower()!='.xlsx' or out.exists() or out.is_symlink():raise ValueError('Choose a new XLSX path')
    with transaction(ws):
        if report['state']!='ready' or refresh_report(ws,report)!=report:raise ValueError('Report stale or unconfirmed')
        r=get_register(ws,report['register']['id']);fields=r['spec']['fields'];book=Workbook();summary=book.active;summary.title='Summary';detail=book.create_sheet('Register');trace=book.create_sheet('Trace')
        summary.append(['DRAFT / REVIEWED LEDGER SUMMARY',r['spec']['title']]);summary.append(['Scope',report['scope']]);summary.append(['From',report['start']]);summary.append(['To',report['end']]);summary.append(['As of',report['as_of']]);summary.append(['Metric','Value (exact text)'])
        for k,v in report['metrics'].items():summary.append([k,str(v)])
        detail.append(['record_id','scope','event_date','version','reviewer']+[f['label'] for f in fields]);trace.append(['Record ID','Version','Record SHA256','Origin (JSON)','Exact values (JSON)'])
        for p in report['rows']:
            x=ws.get('register_row',p['id'],p['version']);detail.append([x['record_id'],x['scope'],x['event_date'],x['version'],x['reviewer']]+[spreadsheet_value(f,x['values'][f['id']]) for f in fields]);trace.append([x['record_id'],x['version'],x['digest'],canon(x['origin']),canon(x['values'])])
        for sh in book:
            sh.freeze_panes='A2'
            for c in sh[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='285D4C')
            for col in sh.columns:
                sh.column_dimensions[get_column_letter(col[0].column)].width=min(65,max(14,max(len(str(c.value or '')) for c in col)+2))
                for c in col:
                    # Excel must not interpret imported text as formulas.
                    if isinstance(c.value,str):c.data_type='s'
        trace.append(['REPORT SNAPSHOT',digest(report),canon(report['register'])]);out.parent.mkdir(parents=True,exist_ok=True)
        try:
            with out.open('xb') as f:book.save(f)
        except BaseException:
            out.unlink(missing_ok=True);raise
        finally:book.close()
    return out


def example_spec():
    return {'title':'Administrative register (synthetic)', 'fields':[schema('subject','text','Subject'),schema('received','integer','Received',True,True),schema('resolved','integer','Resolved',True,True),schema('state','text','State')], 'metrics':[{'label':'Number of records','op':'count'},{'label':'Total received','op':'sum','field':'received'},{'label':'Total resolved','op':'sum','field':'resolved'},{'label':'Completed records','op':'count_equals','field':'state','equals':'done'}]}


def propose_register_from_skill(ws,skill_id):
    """Learn fields from a reviewed skill; numeric aggregation is only a proposal."""
    s=active_skill(ws,skill_id);fields=[];mapping={};suggestions=[];seen=set()
    for f in s['profile']['fields']:
        k=f['id']
        if k in RESERVED or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}',k):k='F'+digest([skill_id,k])[:20]
        if k in mapping or norm(f['label']) in seen:raise ValueError('Ambiguous repeated label; assign separate register fields manually')
        seen.add(norm(f['label']));mapping[k]=f['id'];fields.append(schema(k,f['type'],f['label'],f['required'],f.get('nonnegative',False) if f['type'] in ('integer','decimal') else False))
        if f['type'] in ('integer','decimal'):suggestions.append({'label':'Total '+f['label'].replace(':',' '),'op':'sum','field':k})
    spec=register_spec({'title':'Register from '+skill_id,'fields':fields,'metrics':[{'label':'Number of records','op':'count'}]})
    return {'skill':pin(s),'spec':spec,'field_mapping':mapping,'suggested_metrics':suggestions,'status':'proposal_only','warning':'Confirm each field meaning and aggregation; identifiers, ratios and cumulative values must not be blindly summed.'}


def check_export_current(ws,path):
    """Hash verification and live freshness are different checks; old exports stay immutable."""
    p=Path(path);result={'file_hashes_match':False,'sources_current':False,'status':'needs_review'}
    try:
        result['file_hashes_match']=verify_bundle(p)
        if not result['file_hashes_match']:return {**result,'reason':'Output files changed'}
        m=json.loads((p/'bundle.json').read_text(encoding='utf-8'));c,_=checked_case(ws,m['case']['id'],m['as_of'])
        if pin(c)!=m['case']:return {**result,'reason':'Case snapshot changed'}
        graph=m['graph']['id']
        if not graph.startswith('B_') or pin(get_graph(ws,graph[2:]))!=m['graph']:return {**result,'reason':'Graph or template changed'}
        return {**result,'sources_current':True,'status':'current_draft_only','reason':'Hashes and current case/graph pins match; still requires human review'}
    except (KeyError,ValueError,TypeError,OSError,ArithmeticError) as e:return {**result,'reason':str(e)}
