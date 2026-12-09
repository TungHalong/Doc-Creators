"""V0.6: deterministic, supervised induction of reusable document skills.
Original data remain data, not instructions. No eval, macros or automatic issue.
"""
from __future__ import annotations
import ast, copy, json, re, shutil, tempfile, uuid, zipfile
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
from xml.etree import ElementTree as ET
from docx import Document
from openpyxl import load_workbook
from openpyxl.utils.cell import range_boundaries, get_column_letter
from core import check_file, all_paras, read_document, digest, hash_bytes, clean, norm, now, valid_date, validate_docx

KINDS={
 'report':('Báo cáo',['Phạm vi, kỳ báo cáo','Kết quả thực hiện','Hạn chế, nguyên nhân','Kiến nghị']),
 'submission':('Tờ trình',['Sự cần thiết','Căn cứ, thẩm quyền','Nội dung đề nghị','Hồ sơ kèm theo']),
 'plan':('Kế hoạch',['Mục đích, yêu cầu','Nội dung','Thời gian, tiến độ','Phân công, tổ chức thực hiện']),
 'decision':('Quyết định',['Căn cứ, thẩm quyền','Nội dung quyết định','Hiệu lực','Trách nhiệm thi hành']),
 'form':('Biểu mẫu',['Thông tin định danh','Trường dữ liệu','Bảng tổng hợp','Xác nhận']),
 'lesson':('Giáo án giáo dục, hành chính',['Mục tiêu học tập','Nội dung','Phương pháp','Thời lượng','Đánh giá']),
 'reply':('Công văn',['Dẫn chiếu','Nội dung','Nơi nhận']),
 'minutes':('Biên bản',['Thời gian, địa điểm','Thành phần','Nội dung','Xác nhận']),
 'notice':('Thông báo',['Nội dung','Đối tượng','Thời điểm']),
 'other':('Khác',['Nội dung cần xác nhận'])}
TYPES={'text','integer','decimal','date','boolean'}
FIELD=re.compile(r'\{\{([A-Za-z][A-Za-z0-9_]{0,63})\}\}')
BLANK=re.compile(r'^\s*([^:\n]{2,100})\s*:\s*(?:[.·…_]{2,}\s*)?$')
CELLREF=re.compile(r'\b\$?([A-Za-z]{1,3})\$?([1-9]\d{0,6})\b')
LIMIT=1000


def protected_package(path):
    """Conservative preflight for files which will be reopened in Office."""
    with zipfile.ZipFile(path) as z:
        for item in z.infolist():
            name=item.filename.lower()
            if any(x in name for x in ('vbaproject','embeddings/','externallinks/','connections.xml','activex/','customui/','querytables/')):
                raise ValueError('Mẫu có thành phần nhúng/ngoại vi chưa được hỗ trợ')
            if name.endswith('.rels'):
                root=ET.fromstring(z.read(item))
                if any(x.get('TargetMode','').lower()=='external' for x in root):
                    raise ValueError('Mẫu có liên kết ngoài; cần làm sạch trước')
            if name.startswith('word/') and name.endswith('.xml'):
                root=ET.fromstring(z.read(item));ns='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
                for e in root.iter():
                    if e.tag in (ns+'instrText',ns+'fldSimple'):
                        text=(e.text or '')+' '+e.get(ns+'instr','')
                        if re.search(r'\b(DDE(?:AUTO)?|INCLUDETEXT|INCLUDEPICTURE|LINK|DATABASE|IMPORT)\b',text,re.I):
                            raise ValueError('Mẫu Word có trường liên kết hoặc lệnh chưa được hỗ trợ')


def inferred_type(label):
    s=norm(label).replace('_',' ')
    if re.search(r'\b(?:ngay sinh|ngay bat dau|ngay ket thuc|ngay ban hanh|date|birth date)\b',s):return 'date'
    if re.search(r'\b(?:so luong|so nguoi|so phieu|so ho so|quantity|count|headcount)\b',s):return 'integer'
    if re.search(r'\b(?:ty le|kinh phi|don gia|amount|rate|price|decimal)\b',s):return 'decimal'
    return 'text'


def paragraphs(doc):
    # Deduplicate shared headers and merged-cell proxies by XML element identity.
    seen=set();out=[]
    for p in all_paras(doc):
        if p._p not in seen:seen.add(p._p);out.append(p)
    return out


def classify_title(lines):
    for line in lines[:40]:
        s=norm(line)
        for k,(label,_) in KINDS.items():
            marker='giao an' if k=='lesson' else norm(label)
            if k!='other' and (s==marker or s.startswith(marker+' ') or s.startswith(marker+':')):return k
    return 'other'


def parse_formula(formula,sheet):
    """Compile only local cell arithmetic or SUM(range) to inert JSON nodes."""
    if not isinstance(formula,str) or not formula.startswith('=') or len(formula)>300:raise ValueError('Công thức chưa hỗ trợ')
    text=formula[1:].strip();m=re.fullmatch(r'SUM\(\s*(\$?[A-Z]{1,3}\$?[1-9]\d*)\s*:\s*(\$?[A-Z]{1,3}\$?[1-9]\d*)\s*\)',text,re.I)
    if m:
        a,b,c,d=range_boundaries(':'.join(m.groups()).replace('$','').upper())
        if c<a or d<b or (c-a+1)*(d-b+1)>LIMIT:raise ValueError('Khoảng SUM quá lớn hoặc đảo chiều')
        return {'op':'sum','args':[{'op':'ref','ref':sheet+'!'+get_column_letter(col)+str(row)} for row in range(b,d+1) for col in range(a,c+1)]}
    if not re.fullmatch(r'[A-Za-z0-9$().+*/\-\s]+',text) or '**' in text or '//' in text or len(text)>200:raise ValueError('Chỉ hỗ trợ số học và SUM cùng sheet')
    converted=CELLREF.sub(lambda m:'cell_'+m[1].upper()+m[2],text)
    try:root=ast.parse(converted,mode='eval').body
    except (SyntaxError,ValueError) as e:raise ValueError('Công thức chưa hỗ trợ') from e
    def convert(node,depth=0):
        if depth>20:raise ValueError('Công thức quá phức tạp')
        if isinstance(node,ast.Name) and re.fullmatch(r'cell_[A-Z]{1,3}[1-9]\d*',node.id):return {'op':'ref','ref':sheet+'!'+node.id[5:]}
        if isinstance(node,ast.Constant) and type(node.value) in (int,float):return {'op':'number','value':str(number(node.value))}
        if isinstance(node,ast.BinOp) and type(node.op) in (ast.Add,ast.Sub,ast.Mult,ast.Div):return {'op':{ast.Add:'add',ast.Sub:'sub',ast.Mult:'mul',ast.Div:'div'}[type(node.op)],'args':[convert(node.left,depth+1),convert(node.right,depth+1)]}
        if isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.UAdd,ast.USub)):return {'op':'plus' if isinstance(node.op,ast.UAdd) else 'neg','args':[convert(node.operand,depth+1)]}
        raise ValueError('Công thức chưa hỗ trợ')
    return convert(root)


def dependencies(node):
    return [node['ref']] if node['op']=='ref' else [r for arg in node.get('args',[]) for r in dependencies(arg)]


def number(value):
    if type(value) not in (int,float,str,Decimal) or not re.fullmatch(r'[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d{1,2})?',str(value)) or len(str(value))>70:raise ValueError('Giá trị số không hợp lệ')
    try:d=Decimal(str(value))
    except InvalidOperation as e:raise ValueError('Giá trị số không hợp lệ') from e
    if not d.is_finite() or abs(d)>Decimal('1e15') or d!=0 and abs(d)<Decimal('1e-15'):raise ValueError('Giá trị ngoài giới hạn tính toán')
    return d


def evaluate(node,resolve):
    op=node['op']
    if op=='ref':return number(resolve(node['ref']))
    if op=='number':return number(node['value'])
    a=[evaluate(x,resolve) for x in node['args']]
    with localcontext() as ctx:
        ctx.prec=28
        if op=='sum':r=sum(a,Decimal(0))
        elif op=='add':r=a[0]+a[1]
        elif op=='sub':r=a[0]-a[1]
        elif op=='mul':r=a[0]*a[1]
        elif op=='div':
            if not a[1]:raise ValueError('Chia cho 0')
            r=a[0]/a[1]
        elif op=='plus':r=a[0]
        elif op=='neg':r=-a[0]
        else:raise ValueError('Phép tính chưa hỗ trợ')
    return number(r)


def discover(path):
    p=check_file(path);ext=p.suffix.lower();h=hash_bytes(p.read_bytes());fields={};rules=[];headings=[];lines=[];issues=[]
    if ext in ('.docx','.xlsx'):protected_package(p)
    def add(key,label,loc,mode):
        if key not in fields:fields[key]={'id':key,'label':label,'type':inferred_type(label),'required':True,'nonnegative':inferred_type(label)=='integer','locations':[]}
        f=fields[key];f['locations'].append({'locator':loc,'mode':mode})
    def blank(label,loc,mode):
        stem='slot_'+digest(norm(label))[:12];i=1
        while stem+'_'+str(i) in fields:i+=1
        add(stem+'_'+str(i),label,loc,mode)
    # Reserve slot_ prefix to keep automatic fields distinct from declared placeholders.
    def explicit(key,label,loc,mode):
        if key.startswith('slot_'):raise ValueError('Tiền tố slot_ dành cho trường tự sinh')
        add(key,label,loc,mode)
    if ext=='.docx':
        doc=Document(p);ps=paragraphs(doc);idx={x._p:i for i,x in enumerate(ps,1)}
        for i,para in enumerate(ps,1):
            t=para.text;loc=f'P{i}'
            if t.strip():lines.append(t)
            if (para.style.name.startswith('Heading') or re.match(r'^\s*(?:(?:[IVXLCDM]+|\d+)[.)]\s+\S|Điều\s+\d+[.:]\s*\S)',t,re.I)) and t.strip():headings.append({'locator':loc,'title':t[:180]})
            ms=list(FIELD.finditer(t))
            for m in ms:explicit(m[1],m[1],loc,'placeholder')
            if '{{' in FIELD.sub('',t) or '}}' in FIELD.sub('',t):issues.append({'locator':loc,'message':'Placeholder không đúng cú pháp; cần sửa mẫu'})
            m=BLANK.fullmatch(t)
            if m and not ms:blank(m[1].strip(),loc,'label_line')
        # Detect adjacent empty cells only for a simple pair; merged or multi-blank rows need manual marking.
        for table in doc.tables:
            for row in table.rows:
                cells=row.cells
                if len(cells)!=2 or cells[0]._tc is cells[1]._tc:continue
                label=cells[0].text.strip();right=cells[1]
                if label and len(label)<=100 and '\n' not in label and not right.text.strip() and len(right.paragraphs)==1 and not right.tables:
                    loc=f'P{idx[right.paragraphs[0]._p]}'
                    if not any(any(x['locator']==loc for x in f['locations']) for f in fields.values()):blank(label,loc,'blank_cell')
        issues.append({'locator':'DOCX','message':'Chỉ nhận dạng thân văn bản, bảng đơn giản, đầu/chân trang; hình, biểu mẫu lặp động, hộp chữ cần đối chiếu.', 'advisory':True})
    elif ext=='.xlsx':
        w=load_workbook(p,data_only=False,keep_links=False)
        try:
            for s in w:
                if s.max_row*s.max_column>200000:raise ValueError('Sheet quá lớn')
                for row in s.iter_rows():
                    for c in row:
                        t=c.value;loc=s.title+'!'+c.coordinate
                        if t is None:continue
                        if c.data_type=='f':
                            try:rules.append({'target':loc,'formula':t,'expr':parse_formula(t,s.title)})
                            except ValueError as e:issues.append({'locator':loc,'message':str(e)})
                        elif isinstance(t,str):
                            lines.append(t)
                            m=FIELD.fullmatch(t.strip())
                            if m:explicit(m[1],m[1],loc,'xlsx_cell')
                            elif '{{' in t or '}}' in t:issues.append({'locator':loc,'message':'Placeholder Excel phải chiếm toàn ô'})
                            elif t.rstrip().endswith(':') and len(t)<=100 and c.column<16384:
                                nxt=s.cell(c.row,c.column+1)
                                if nxt.value is None and nxt.__class__.__name__!='MergedCell':blank(t.rstrip()[:-1],s.title+'!'+nxt.coordinate,'xlsx_cell')
            if not rules:issues.append({'locator':'XLSX','message':'Không có công thức được nhận diện.', 'advisory':True})
        finally:w.close()
    elif ext in ('.pdf','.txt'):
        d=read_document(p)
        for seg in d['segments']:
            t=seg['text'];lines.append(t);m=BLANK.fullmatch(t)
            if m:blank(m[1],seg['locator'],'reference_only')
            for m in FIELD.finditer(t):explicit(m[1],m[1],seg['locator'],'reference_only')
        issues.append({'locator':ext,'message':'Chỉ học cấu trúc/trường từ lớp chữ, chưa sinh bản giữ nguyên bố cục.', 'advisory':True})
    else:raise ValueError('Chỉ nhận DOCX, XLSX, TXT, PDF có lớp chữ')
    if len(fields)>300 or len(rules)>200:raise ValueError('Mẫu quá phức tạp; chia nhỏ hoặc thiết kế lại')
    locs={loc['locator']:f['id'] for f in fields.values() for loc in f['locations'] if loc['mode']=='xlsx_cell'}
    targets={r['target'] for r in rules}
    if ext=='.xlsx':
        for r in rules:
            r['dependencies']=sorted(set(dependencies(r['expr'])))
            for d in r['dependencies']:
                if d not in locs and d not in targets:issues.append({'locator':r['target'],'message':'Tham chiếu '+d+' chưa được khai báo là đầu vào hoặc công thức; không dùng lại số liệu mẫu'})
                elif d in locs and fields[locs[d]]['type']=='text':fields[locs[d]]['type']='decimal'
        try:order_rules(rules)
        except ValueError as e:issues.append({'locator':'XLSX','message':str(e)})
    if not fields:issues.append({'locator':ext,'message':'Chưa nhận diện trường; cần thêm placeholder hoặc dòng nhãn trống.'})
    kind=classify_title(lines)
    # Infer only an unambiguous pair from explicit labels; no inference across unrelated dates.
    start=[f['id'] for f in fields.values() if norm(f['label']).replace('_',' ') in ('ngay bat dau','start date')]
    end=[f['id'] for f in fields.values() if norm(f['label']).replace('_',' ') in ('ngay ket thuc','end date')]
    constraints=[{'op':'date_order','start':start[0],'end':end[0],'basis':'Hai nhãn ngày bắt đầu / ngày kết thúc'}] if len(start)==len(end)==1 else []
    return {'schema':1,'source_hash':h,'filename':p.name,'format':ext,'kind':kind,'fields':list(fields.values()),'headings':headings[:100],'suggested_outline':KINDS[kind][1],'rules':rules,'constraints':constraints,'issues':issues,'status':'proposal_only','note':'Quy tắc suy ra từ dấu hiệu cấu trúc, chưa chứng minh đúng nghiệp vụ. Không dùng lại dữ kiện mẫu.'}


def order_rules(rules):
    remaining={r['target']:r for r in rules};done=[];targets=set(remaining)
    while remaining:
        available=[r for r in remaining.values() if not (set(r.get('dependencies',dependencies(r['expr'])))&set(remaining))]
        if not available:raise ValueError('Công thức có vòng phụ thuộc')
        for r in available:done.append(r);del remaining[r['target']]
    return done


def field_value(f,value):
    if value is None or value=='':
        if f['required']:raise ValueError(f"Thiếu trường {f['id']}")
        return None
    t=f['type']
    if t=='text':
        if not isinstance(value,str) or not value.strip() or len(value)>20000 or '{{' in value or '}}' in value:raise ValueError('Chuỗi không hợp lệ: '+f['id'])
        return value.strip()
    if t=='boolean':
        if type(value) is not bool:raise ValueError('Cần true/false: '+f['id'])
        return value
    if t=='date':
        if not isinstance(value,str) or not valid_date(value):raise ValueError('Ngày phải dạng YYYY-MM-DD: '+f['id'])
        return value
    n=number(value)
    if t=='integer' and n!=n.to_integral_value():raise ValueError('Cần số nguyên: '+f['id'])
    if f.get('nonnegative') and n<0:raise ValueError('Không nhận số âm: '+f['id'])
    return n


def compute(profile,values):
    if not isinstance(values,dict):raise ValueError('Dữ liệu đầu vào phải là JSON object')
    fields=profile['fields'];ids={f['id'] for f in fields}
    if set(values)-ids:raise ValueError('Trường chưa khai báo: '+', '.join(sorted(set(values)-ids)))
    vals={f['id']:field_value(f,values.get(f['id'])) for f in fields}
    for c in profile.get('constraints',[]):
        a,b=vals.get(c['start']),vals.get(c['end'])
        if c['op']!='date_order':raise ValueError('Điều kiện chưa hỗ trợ')
        if a is not None and b is not None and a>b:raise ValueError('Ngày bắt đầu sau ngày kết thúc')
    cells={loc['locator']:vals[f['id']] for f in fields for loc in f['locations'] if loc['mode']=='xlsx_cell'}
    calculated={}
    for r in order_rules(profile['rules']):
        def resolve(ref):
            if ref not in cells or cells[ref] is None:raise ValueError('Thiếu giá trị công thức '+ref)
            return cells[ref]
        result=evaluate(r['expr'],resolve);cells[r['target']]=result;calculated[r['target']]=result
    return vals,calculated


def checks(profile):
    """Automatically propose tests; independent business cases still required."""
    sample={f['id']:{'text':'Dữ liệu giả lập','date':'2026-01-01','boolean':True,'integer':2,'decimal':'2'}[f['type']] for f in profile['fields']}
    cases=[{'id':'valid_example','values':sample,'expect':'pass'}]
    for f in profile['fields']:
        k=f['id'];t=f['type']
        if f['required']:cases.append({'id':'missing_'+k,'values':{x:y for x,y in sample.items() if x!=k},'expect':'reject'})
        invalid={'text':123,'date':'2026-02-30','boolean':'true','integer':'1.5','decimal':'abc'}[t]
        cases.append({'id':'type_'+k,'values':{**sample,k:invalid},'expect':'reject'})
        if f['nonnegative'] and t in ('integer','decimal'):cases.append({'id':'negative_'+k,'values':{**sample,k:-1},'expect':'reject'})
    for c in profile.get('constraints',[]):
        cases.append({'id':'date_order_'+c['start'],'values':{**sample,c['start']:'2026-12-02',c['end']:'2026-12-01'},'expect':'reject'})
    cases.append({'id':'unknown_field','values':{**sample,'__unknown__':1},'expect':'reject'})
    return cases


def run_checks(profile,extra=()):
    results=[]
    for case in checks(profile)+list(extra):
        try:
            _,calc=compute(profile,case['values']);actual='pass';detail=''
            if 'calculated' in case and calc!={k:number(v) for k,v in case['calculated'].items()}:actual='wrong_result';detail='Kết quả phép tính không khớp giá trị kỳ vọng'
        except (ValueError,InvalidOperation,TypeError) as e:actual='reject';detail=str(e)
        results.append({'id':case['id'],'expect':case['expect'],'actual':actual,'passed':actual==case['expect'],'detail':detail})
    return results


def compare_profiles(old,new):
    a={f['id']:f for f in old['fields']};b={f['id']:f for f in new['fields']}
    ar={r['target']:r for r in old['rules']};br={r['target']:r for r in new['rules']}
    return {'added_fields':sorted(b.keys()-a.keys()),'removed_fields':sorted(a.keys()-b.keys()),
            'changed_fields':sorted(k for k in a.keys()&b.keys() if a[k]!=b[k]),
            'added_formulas':sorted(br.keys()-ar.keys()),'removed_formulas':sorted(ar.keys()-br.keys()),
            'changed_formulas':sorted(k for k in ar.keys()&br.keys() if ar[k]!=br[k]),
            'constraints_changed':old.get('constraints',[])!=new.get('constraints',[]),'heading_changed':old['headings']!=new['headings'],'kind_changed':old['kind']!=new['kind']}


def stage(ws,id,path,reviewer,*,permitted=False):
    if not permitted:raise ValueError('Cần xác nhận được phép xử lý và lưu mẫu')
    p=check_file(path);profile=discover(p);h=profile['source_hash'];dest=ws.root/'skill_objects'/(h+p.suffix.lower());dest.parent.mkdir(exist_ok=True)
    if not dest.exists():shutil.copy2(p,dest)
    if hash_bytes(dest.read_bytes())!=h:raise ValueError('Mẫu lưu không khớp')
    try:old=ws.get('skill',id)
    except KeyError:old=None
    return ws.put('skill',id,{'status':'pending','profile':profile,'object':str(dest.relative_to(ws.root)),'source_hash':h,'parent_version':old['version'] if old else None,'changes':compare_profiles(old['profile'],profile) if old else {}},reviewer)


def object_path(ws,s):
    p=(ws.root/s['object']).resolve()
    if not p.is_relative_to(ws.root/'skill_objects') or not p.is_file() or hash_bytes(p.read_bytes())!=s['source_hash']:raise ValueError('Mẫu gốc bị thay đổi hoặc thiếu')
    return p


def activate(ws,id,expected_version,reviewer,kind,overrides=None,extra_tests=(),*,approved=False,clean_template=False):
    if not approved or not clean_template or kind not in KINDS:raise ValueError('Cần duyệt loại văn bản và quy tắc')
    old=ws.get('skill',id)
    if old['version']!=expected_version or old['status'] not in ('pending','active'):raise ValueError('Phiên bản mẫu đã thay đổi hoặc bị thu hồi')
    p=object_path(ws,old);base=discover(p);base['filename']=old['profile']['filename']
    if old['status']=='pending' and digest(base)!=digest(old['profile']):raise ValueError('Kết quả học mẫu đã thay đổi; nhập lại')
    if any(not x.get('advisory') for x in base['issues']):raise ValueError('Mẫu còn lỗi chặn: '+ '; '.join(x['message'] for x in base['issues'] if not x.get('advisory')))
    profile=copy.deepcopy(old['profile'] if old['status']=='active' else base);profile['kind']=kind;profile['suggested_outline']=KINDS[kind][1]
    overrides=overrides or {};ids={f['id'] for f in profile['fields']}
    if set(overrides)-ids:raise ValueError('Sửa trường không tồn tại')
    ignored=set()
    for f in profile['fields']:
        change=copy.deepcopy(overrides.get(f['id'],{}))
        if not isinstance(change,dict) or set(change)-{'type','required','nonnegative','ignore'}:raise ValueError('Chỉ sửa kiểu, bắt buộc, không âm hoặc bỏ trường tự suy ra')
        ignore=change.pop('ignore',False)
        if type(ignore) is not bool:raise ValueError('ignore phải là true/false')
        if ignore:
            if not f['id'].startswith('slot_'):raise ValueError('Không thể bỏ placeholder được khai báo trong mẫu')
            ignored.add(f['id']);continue
        f.update(change)
        if f['type'] not in TYPES or type(f['required']) is not bool or type(f['nonnegative']) is not bool:raise ValueError('Quy tắc trường không hợp lệ')
        if f['nonnegative'] and f['type'] not in ('integer','decimal'):raise ValueError('Không âm chỉ áp dụng số')
    profile['fields']=[f for f in profile['fields'] if f['id'] not in ignored]
    if not profile['fields']:raise ValueError('Cần ít nhất một trường đầu vào')
    active={f['id']:f for f in profile['fields']}
    profile['constraints']=[c for c in profile.get('constraints',[]) if c['start'] in active and c['end'] in active]
    if any(active[c['start']]['type']!='date' or active[c['end']]['type']!='date' for c in profile['constraints']):raise ValueError('Quy tắc thứ tự ngày cần hai trường kiểu date')
    if profile['rules']:
        referenced={d for r in profile['rules'] for d in r['dependencies']}
        for f in profile['fields']:
            if any(loc['locator'] in referenced for loc in f['locations']) and (not f['required'] or f['type'] not in ('integer','decimal')):raise ValueError('Đầu vào công thức phải là trường số bắt buộc: '+f['id'])
        if not extra_tests or not any(c.get('expect')=='pass' and 'calculated' in c for c in extra_tests):raise ValueError('Công thức cần ít nhất một ca số liệu kỳ vọng do người duyệt cung cấp')
    if not isinstance(extra_tests,(list,tuple)) or len(extra_tests)>100:raise ValueError('Tối đa 100 ca kiểm thử bổ sung')
    for c in extra_tests:
        if c.get('expect') not in ('pass','reject') or not isinstance(c.get('values'),dict) or not clean(c.get('id')):raise ValueError('Ca kiểm thử bổ sung không hợp lệ')
    results=run_checks(profile,extra_tests)
    if not all(x['passed'] for x in results):raise ValueError('Chưa đạt kiểm thử: '+', '.join(x['id'] for x in results if not x['passed']))
    # Record rule corrections as a new version, without learning previous case values.
    profile['status']='reviewed_rules';return ws.put('skill',id,{'status':'active','profile':profile,'object':old['object'],'source_hash':old['source_hash'],'parent_version':old['version'],'tests':results,'reviewed_at':now(),'static_content_reviewed':True,'changes':compare_profiles(old['profile'],profile)},reviewer)


def revoke(ws,id,reviewer,*,approved=False):
    if not approved:raise ValueError('Cần xác nhận thu hồi')
    s=ws.get('skill',id);data={k:v for k,v in s.items() if k not in ('id','version','digest','reviewer')};data['status']='revoked';return ws.put('skill',id,data,reviewer)


def suggest(ws,kind):
    if kind not in KINDS:raise ValueError('Loại không hợp lệ')
    return [{'id':x['id'],'version':x['version'],'digest':x['digest'],'kind':kind,'fields':[{'id':f['id'],'type':f['type'],'required':f['required']} for f in x['profile']['fields']],'outline':x['profile']['suggested_outline']} for x in ws.latest('skill') if x['status']=='active' and x['profile']['kind']==kind and object_path(ws,x)]


def model_context(ws,id,kind):
    s=ws.get('skill',id)
    if s['status']!='active' or s['profile']['kind']!=kind:raise ValueError('Kỹ năng chưa duyệt hoặc khác loại văn bản')
    object_path(ws,s)
    # Do not send template paragraphs, filled examples or case values to the model.
    outline='; '.join(s['profile']['suggested_outline'])
    headings=[re.sub(r'^\s*(?:[IVXLCDM]+|\d+)[.)]\s*','',h['title']).strip() for h in s['profile']['headings']]
    headings=[h for h in headings if h and not re.search(r'\d|\{\{|\}\}',h)]
    if headings:outline+='; Tiêu đề cấu trúc mẫu đã duyệt: '+ '; '.join(headings[:20])
    fields='; '.join(f['id']+' ('+f['type']+(', bắt buộc' if f['required'] else ', tùy chọn')+')' for f in s['profile']['fields'])
    return [{'rule':'Dàn ý kỹ năng đã duyệt: '+outline+'. Trường cần đối chiếu: '+fields+'. Chỉ sử dụng dữ kiện ma trận hiện tại, không tự điền dữ liệu thiếu.'}], {'id':id,'version':s['version'],'digest':s['digest'],'kind':kind}


def verify_context(ws,manifest):
    _,current=model_context(ws,manifest['id'],manifest['kind'])
    if current!=manifest:raise ValueError('Kỹ năng thay đổi sau khi tạo đề xuất AI; tạo lại')
    return True


def propose_values(ws,id,case,as_of):
    """Find exact label/value pairs, retaining original evidence and conflicts.
    Never borrow from other cases or use previous template example values.
    """
    skill=ws.get('skill',id)
    if skill['status']!='active':raise ValueError('Kỹ năng chưa duyệt')
    object_path(ws,skill)
    case_record=ws.get('case',case)
    if ws.regenerate_check(case):raise ValueError('Nguồn hồ sơ đã thay đổi')
    sources=[ws.get('source',x['id']) for x in case_record['sources']]
    refs=ws.source_refs([s['id'] for s in sources if s['role']=='facts'],as_of)
    bypos={(r['id'],r['locator']):r for r in refs}
    rows=[]
    for f in skill['profile']['fields']:
        labels={norm(f['label']).replace('_',' ')}
        if not f['id'].startswith('slot_'):labels.add(norm(f['id']).replace('_',' '))
        hits=[]
        def add(raw,evidence):
            if not all(ws.verify(r,as_of) for r in evidence):return
            try:
                val=raw
                if f['type']=='boolean':
                    if norm(raw) not in ('co','khong','true','false'):return
                    val=norm(raw) in ('co','true')
                val=field_value(f,val)
                if isinstance(val,Decimal):val=str(val.normalize()) if val else '0'
                if val is not None:hits.append({'value':val,'evidence':evidence})
            except (ValueError,TypeError):pass
        for r in refs:
            q=r['quote'];left,sep,right=q.partition(':')
            if sep and norm(left).replace('_',' ') in labels and clean(right):add(clean(right),[r])
            # Adjacent Excel cell, same sheet/row only; no inference from blanks.
            if norm(q.rstrip(':')).replace('_',' ') in labels:
                loc=r['locator'];m=re.fullmatch(r'(.*!)((?:[A-Z]{1,3}))([1-9]\d*)',loc)
                if m:
                    from openpyxl.utils.cell import column_index_from_string
                    col=column_index_from_string(m[2]);nextref=bypos.get((r['id'],m[1]+get_column_letter(col+1)+m[3])) if col<16384 else None
                    if nextref:add(nextref['quote'],[r,nextref])
        distinct={json.dumps(x['value'],ensure_ascii=False,sort_keys=True) for x in hits}
        rows.append({'field':f['id'],'status':'missing' if not hits else 'candidate' if len(distinct)==1 else 'conflict','candidates':hits[:20],'truncated':len(hits)>20})
    return {'status':'proposal_only','skill':{'id':id,'version':skill['version'],'digest':skill['digest']},'case':case,'case_digest':case_record['digest'],'rows':rows,'notice':'Đối chiếu từng ứng viên; không tự áp dụng, không coi nguồn thiếu là 0.'}


def accept_candidates(ws,proposal,as_of,*,confirmed=False):
    if not confirmed:raise ValueError('Cần đối chiếu và xác nhận ứng viên')
    fresh=propose_values(ws,proposal['skill']['id'],proposal['case'],as_of)
    if digest(fresh)!=digest(proposal):raise ValueError('Đề xuất hoặc nguồn đã đổi; tìm lại ứng viên')
    selected={r['field']:r['candidates'][0]['value'] for r in fresh['rows'] if r['status']=='candidate'}
    return copy.deepcopy(selected),{'proposal':fresh,'as_of':as_of,'selected':copy.deepcopy(selected)}


def text_value(v):
    if v is None:return ''
    if type(v) is bool:return 'Có' if v else 'Không'
    return str(v)


def replace_span(p,start,end,value):
    runs=p.runs;pos=0;first=last=None
    for i,r in enumerate(runs):
        stop=pos+len(r.text)
        if first is None and pos<=start<stop:first=(i,start-pos)
        if pos<end<=stop:last=(i,end-pos);break
        pos=stop
    if first is None or last is None:raise ValueError('Không thể điền vị trí Word; cần mẫu đơn giản hơn')
    a,x=first;b,y=last
    if a==b:runs[a].text=runs[a].text[:x]+value+runs[a].text[y:]
    else:
        runs[a].text=runs[a].text[:x]+value
        for i in range(a+1,b):runs[i].text=''
        runs[b].text=runs[b].text[y:]


def generate(ws,id,expected_version,values,parent,reviewer,*,confirmed=False,evidence_bundle=None):
    if not confirmed or not clean(reviewer):raise ValueError('Cần xác nhận dữ liệu của hồ sơ hiện tại')
    s=ws.get('skill',id)
    if s['status']!='active' or s['version']!=expected_version:raise ValueError('Kỹ năng chưa duyệt hoặc đã đổi phiên bản')
    p=object_path(ws,s);profile=s['profile'];vals,calc=compute(profile,values);ext=profile['format']
    evidence={}
    if evidence_bundle is not None:
        proposal=evidence_bundle['proposal']
        if proposal['skill']['id']!=id or proposal['skill']['version']!=expected_version:raise ValueError('Căn cứ thuộc kỹ năng khác hoặc phiên bản cũ')
        selected,fresh=accept_candidates(ws,proposal,evidence_bundle['as_of'],confirmed=True)
        if digest(fresh)!=digest(evidence_bundle):raise ValueError('Gói căn cứ đã đổi')
        for row in proposal['rows']:
            k=row['field']
            if k in selected and vals[k]==field_value(next(f for f in profile['fields'] if f['id']==k),selected[k]):evidence[k]=row['candidates']

    if ext not in ('.docx','.xlsx'):raise ValueError('Mẫu PDF/TXT chỉ dùng để học cấu trúc, chưa kết xuất giữ bố cục')
    parent=Path(parent).resolve();parent.mkdir(parents=True,exist_ok=True);final=parent/('draft_'+uuid.uuid4().hex)
    with tempfile.TemporaryDirectory(dir=parent,prefix='.pending_') as tmp:
        tmp=Path(tmp);out=tmp/('draft'+ext)
        if ext=='.docx':
            doc=Document(p);ps=paragraphs(doc)
            for i,para in enumerate(ps,1):
                for m in reversed(list(FIELD.finditer(para.text))):replace_span(para,m.start(),m.end(),text_value(vals[m[1]]))
                for f in profile['fields']:
                    for loc in f['locations']:
                        if loc['locator']!=f'P{i}':continue
                        if loc['mode']=='blank_cell':para.add_run(text_value(vals[f['id']]))
                        elif loc['mode']=='label_line':
                            m=BLANK.fullmatch(para.text)
                            if not m:raise ValueError('Vị trí nhãn đã thay đổi')
                            colon=para.text.index(':')+1; suffix=' '+text_value(vals[f['id']])
                            if colon<len(para.text):replace_span(para,colon,len(para.text),suffix)
                            else:para.add_run(suffix)
            if doc.paragraphs:doc.paragraphs[0].insert_paragraph_before('DỰ THẢO - CHƯA PHÊ DUYỆT')
            else:doc.add_paragraph('DỰ THẢO - CHƯA PHÊ DUYỆT')
            doc.save(out)
            if any(FIELD.search(x.text) for x in paragraphs(Document(out))):raise ValueError('Còn trường chưa điền')
            validation=validate_docx(out)
        else:
            w=load_workbook(p,data_only=False,keep_links=False)
            try:
                def put(loc,v):
                    sheet,cell=loc.rsplit('!',1);c=w[sheet][cell];c.value=float(v) if isinstance(v,Decimal) else v
                    if isinstance(v,str):c.data_type='s' # text is not a formula
                for f in profile['fields']:
                    for loc in f['locations']:put(loc['locator'],vals[f['id']])
                for loc,v in calc.items():put(loc,v) # validated numeric snapshot, no executable formula
                if any(c.data_type=='f' for sheet in w for row in sheet.iter_rows() for c in row):raise ValueError('Còn công thức chưa xử lý')
                sheet=w.create_sheet('DRAFT_REVIEW');w.active=sheet;sheet.append(['DỰ THẢO - CHƯA PHÊ DUYỆT']);sheet.append(['Công thức đã chuyển thành kết quả tại thời điểm xuất.'])
                w.save(out)
            finally:w.close()
            validation={'complete':False,'warnings':['Kết quả tính tĩnh; cần đối chiếu nghiệp vụ và trình bày.']}
        current=ws.get('skill',id)
        if current['version']!=expected_version or current['digest']!=s['digest']:raise ValueError('Kỹ năng thay đổi trong khi kết xuất')
        object_path(ws,current)
        if evidence_bundle is not None:accept_candidates(ws,evidence_bundle['proposal'],evidence_bundle['as_of'],confirmed=True)
        manifest={'status':'DRAFT_ONLY','skill_id':id,'version':s['version'],'skill_digest':s['digest'],'source_hash':s['source_hash'],'reviewer':reviewer,'input_hash':digest(values),'source_evidence':evidence,'manual_fields':sorted(set(vals)-set(evidence)),'case_digest':evidence_bundle['proposal']['case_digest'] if evidence_bundle else None,'calculated':{k:str(v) for k,v in calc.items()},'validation':validation,'output_hash':hash_bytes(out.read_bytes()),'warning':'Không xác nhận thẩm quyền, số liệu đầu vào hoặc thể thức chuyên ngành. Mẫu gốc phải được kiểm tra không còn dữ kiện vụ việc cũ.'}
        (tmp/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8');shutil.move(str(tmp),str(final))
    return final
