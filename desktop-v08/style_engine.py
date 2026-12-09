"""Vietnamese administrative editorial guidance; deterministic diagnostics, not legal validation."""
from __future__ import annotations
import copy,json,re,unicodedata,uuid
from pathlib import Path
from core import clean,norm,digest,check_matrix,KINDS,now
ROOT=Path(__file__).resolve().parent
CAT=json.loads((ROOT/'style_data/catalog.json').read_text(encoding='utf-8'))
PROFILES={x['id']:x for x in CAT['profiles']}
RELATIONS=CAT['relations']
# Match words with Vietnamese accents, not unaccented homographs.
RULES={
 'VAGUE_RESULT':('warning',r'(?<!\w)(?:đạt được (?:những|một số) kết quả nhất định|có (?:nhiều|một số) chuyển biến tích cực|đạt kết quả khả quan|đạt kết quả tốt)(?!\w)','Nêu kết quả cụ thể nếu nguồn có dữ kiện; không tự bổ sung.'),
 'VAGUE_ACTION':('warning',r'(?<!\w)(?:tăng cường hơn nữa|tiếp tục đẩy mạnh|thực hiện tốt|quyết liệt triển khai)(?!\w)','Đối chiếu hành động cụ thể và trách nhiệm với nguồn.'),
 'VAGUE_TIME':('warning',r'(?<!\w)(?:trong thời gian tới|sớm nhất có thể|trong thời gian sớm nhất)(?!\w)','Ghi mốc thời gian đã được xác nhận nếu có; không tự đặt hạn.'),
 'ABSOLUTE':('warning',r'(?<!\w)(?:tuyệt đối không có|hoàn thành xuất sắc toàn bộ|bảo đảm tuyệt đối|chắc chắn đạt)(?!\w)','Đối chiếu nhận định tuyệt đối với phạm vi và dữ liệu.'),
 'REDUNDANT':('suggestion',r'(?<!\w)(?:nhằm mục đích để|cần phải tiến hành thực hiện|phối hợp cùng với|trong quá trình tiến hành thực hiện)(?!\w)','Cân nhắc rút gọn, giữ nguyên nghĩa.'),
 'COLLOQUIAL':('suggestion',r'(?<!\w)(?:nói chung là|kiểu như|cũng khá là|vân vân|rất là)(?!\w)','Cân nhắc cách diễn đạt rõ ràng, trang trọng hơn.'),
 'MISSING':('warning',r'\[(?:CẦN BỔ SUNG[^\]]*|CHƯA XÁC NHẬN[^\]]*)\]|\{\{[^{}]+\}\}','Còn trường chưa hoàn thiện; không coi bản nháp là văn bản hoàn chỉnh.'),
 'UNAPPROVED_CLAIM':('warning',r'(?<!\w)(?:đã được phê duyệt|đã thống nhất hoàn toàn|đã được chấp thuận)(?!\w)','Kiểm tra chứng cứ phê duyệt hoặc quan điểm; đây chỉ là cảnh báo.'),
 'AUTHORITY_TONE':('warning',r'(?<!\w)(?:yêu cầu (?:quý |các )?cơ quan|buộc (?:quý |các )?cơ quan|chỉ đạo (?:quý |các )?cơ quan)(?!\w)','Giọng mệnh lệnh gửi cấp trên hoặc ngang cấp cần kiểm tra thẩm quyền và ngữ cảnh.'),
 'NO_DATA_ZERO':('warning',r'(?<!\w)(?:chưa có (?:dữ liệu|số liệu)[^.!?\n]{0,35}(?:coi là|tính là|ghi là)\s*(?:không phát sinh|0))(?!\w)','Không đồng nhất thiếu dữ liệu với giá trị bằng không.'),
 'LONG_SENTENCE':('suggestion',None,'Câu dài: xem xét tách câu mà không thay đổi nghĩa.'),
 'PUNCTUATION':('suggestion',r'[ \t]+[,;:!?]|[!?]{2,}','Rà soát khoảng trắng/dấu câu.'),
}
# Rules learned from diagnostics are style-only, never facts or authority.
LEARNABLE=set(RULES)-{'MISSING','UNAPPROVED_CLAIM','NO_DATA_ZERO','AUTHORITY_TONE'}

def profile_for(id,kind=None):
    if id not in PROFILES or kind is not None and PROFILES[id]['kind']!=kind:raise ValueError('Dàn ý không phù hợp loại văn bản')
    return copy.deepcopy(PROFILES[id])

def guidance(kind,relation,profile_id=None,query=''):
    if kind not in KINDS or relation not in RELATIONS:raise ValueError('Chọn loại và quan hệ hành chính')
    if profile_id:profile_for(profile_id,kind)
    q=norm(query)
    return {'notice':CAT['notice'],'relation':copy.deepcopy(RELATIONS[relation]),'profiles':[copy.deepcopy(p) for p in PROFILES.values() if p['kind']==kind], 'phrases':[copy.deepcopy(x) for x in CAT['phrases'] if kind in x['kinds'] and x['relation'] in (relation,'any')], 'terms':[copy.deepcopy(t) for t in CAT['terms'] if not q or q in norm(t['term']+' '+t['meaning'])]}

def audit(text,kind,relation):
    if kind not in KINDS or relation not in RELATIONS:raise ValueError('Chọn loại và quan hệ hành chính')
    text=unicodedata.normalize('NFC',str(text))
    if len(text)>180000:raise ValueError('Nội dung quá dài; chia thành các phần')
    out=[]
    def add(rule,line,match):
        sev,_,hint=RULES[rule];out.append({'rule':rule,'severity':sev,'line':line,'match':match[:300],'hint':hint})
    for n,line in enumerate(text.splitlines(),1):
        for rule,(_,pattern,_) in RULES.items():
            if not pattern or rule=='AUTHORITY_TONE' and relation=='down':continue
            for m in re.finditer(pattern,line,re.I):add(rule,n,m.group(0))
        # Sentence length is only a heuristic; abbreviations and punctuation can split text.
        for sentence in re.split(r'(?<=[.!?])\s+',line):
            if len(re.findall(r'\S+',sentence))>48:add('LONG_SENTENCE',n,sentence)
    return {'status':'review_only','kind':kind,'relation':relation,'text_hash':digest(text),'findings':out,'notice':'Cảnh báo biên tập, không tự sửa, không kết luận tính pháp lý hoặc chất lượng toàn văn. Kiểm tra cả trường hợp trích nguyên văn.'}

def structure(draft,profile_id,assignments,ws,as_of):
    """Manual mapping of exact confirmed answers to sections. No invented facts or heading labels from AI."""
    if draft.get('status')!='DRAFT_ONLY' or draft.get('as_of')!=as_of:raise ValueError('Cần bản nháp đúng ngày đối chiếu')
    rows=draft.get('matrix',[]);p=profile_for(profile_id,draft['meta']['kind']);ids=[r['task_id'] for r in rows];valid={s['id'] for s in p['sections']}
    if not rows or len(ids)!=len(set(ids)) or check_matrix(rows,ws,as_of):raise ValueError('Ma trận chưa đủ hoặc nguồn đã thay đổi')
    if not isinstance(assignments,dict) or set(assignments)!=set(ids) or not all(isinstance(x,str) and x in valid for x in assignments.values()):raise ValueError('Phải phân mục đầy đủ, mỗi nhiệm vụ một mục hợp lệ')
    sections=[];warnings=[];body=[];mapping=[]
    # Preserve the original verified incoming reference, not a model-generated one.
    meta=draft['meta']
    if clean(meta.get('incoming_number')):body.append('Liên quan văn bản số '+meta['incoming_number']+', '+(meta.get('issuer') or '[CẦN BỔ SUNG]')+' trình bày nội dung như sau:')
    for s in p['sections']:
        rs=[r for r in rows if assignments[r['task_id']]==s['id']]
        if not rs and not s['required']:continue
        sections.append(s['id']);body.append(f"{len(sections)}. {s['title']}")
        if not rs:
            body.append('[CẦN BỔ SUNG] '+s['title']);warnings.append('Thiếu dữ kiện mục '+s['title'])
        for r in rs:
            body.append(r['answer']);mapping.append({'task_id':r['task_id'],'section':s['id'],'answer_hash':digest(r['answer']),'evidence':copy.deepcopy(r['evidence'])})
    if draft.get('summary'):
        body.append('Số liệu tổng hợp (cần xác nhận):');body.extend(f"{x['group']}: {x['count']} dòng, tổng {x['total']}." for x in draft['summary'])
    return {'status':'proposal_only','draft_digest':digest(draft),'profile':profile_id,'catalog_digest':digest(CAT),'assignments':copy.deepcopy(assignments),'body':body,'mapping':mapping,'warnings':warnings,'notice':'Dàn ý khuyến nghị; không xác nhận thẩm quyền, sự đầy đủ hay tính đúng của dữ kiện.'}

def apply_structure(draft,proposal,ws,as_of,reviewer,approved=False):
    if not approved or not clean(reviewer) or proposal.get('status')!='proposal_only' or proposal.get('draft_digest')!=digest(draft):raise ValueError('Cần xác nhận đúng bản nháp')
    fresh=structure(draft,proposal['profile'],proposal['assignments'],ws,as_of)
    if digest(fresh)!=digest(proposal):raise ValueError('Dàn ý đã thay đổi hoặc dữ liệu không khớp')
    return {**draft,'body':fresh['body'],'original_body':copy.deepcopy(draft['body']),'style_review':{'reviewer':reviewer,'profile':fresh['profile'],'mapping':fresh['mapping'],'reviewed_at':now(),'proposal_digest':digest(fresh)},'warnings':draft['warnings']+fresh['warnings']+['Dàn ý đã được cán bộ đối chiếu; vẫn là dự thảo.']}

def propose_lessons(before,after,kind,relation,profile_id):
    profile_for(profile_id,kind)
    if not clean(before) or not clean(after) or digest(before)==digest(after):raise ValueError('Cần hai phiên bản có khác biệt')
    a,b=audit(before,kind,relation),audit(after,kind,relation)
    old={r['rule'] for r in a['findings']};new={r['rule'] for r in b['findings']}
    return {'status':'proposal_only','before_hash':digest(before),'after_hash':digest(after),'kind':kind,'relation':relation,'profile':profile_id,'catalog_digest':digest(CAT),'candidates':[{'rule_id':r,'rule':RULES[r][2]} for r in sorted((old-new)&LEARNABLE)],'notice':'Chỉ đề xuất cảnh báo đã biến mất; không suy ra quan hệ nhân quả hoặc học mọi chỉnh sửa.'}

def save_lessons(ws,proposal,before,after,selected,reviewer,*,approved=False,consent=False):
    if not approved or not consent or not clean(reviewer):raise ValueError('Cần bản đã duyệt, người duyệt và đồng ý lưu')
    fresh=propose_lessons(before,after,proposal['kind'],proposal['relation'],proposal['profile'])
    if digest(fresh)!=digest(proposal):raise ValueError('Đề xuất hoặc cặp văn bản đã thay đổi')
    allowed={x['rule_id']:x['rule'] for x in fresh['candidates']}
    if not isinstance(selected,list) or not selected or len(set(selected))!=len(selected) or not set(selected)<=allowed.keys():raise ValueError('Chọn quy tắc được đề xuất, không ghi dữ kiện vụ việc')
    payload={'doc_kind':fresh['kind'],'rule':'\n'.join(allowed[x] for x in selected),'rule_ids':selected,'scope':{'relation':fresh['relation'],'profile':fresh['profile']},'status':'approved','before_hash':fresh['before_hash'],'after_hash':fresh['after_hash'],'catalog_digest':fresh['catalog_digest'],'mode':'style_rule_only'}
    # Only keep hashes and generic rules, not text or quotations of the example.
    return ws.put('lesson','L'+uuid.uuid4().hex[:12],payload,reviewer)

def revoke_lesson(ws,id,reviewer,*,approved=False):
    if not approved or not clean(reviewer):raise ValueError('Cần xác nhận thu hồi')
    old=ws.get('lesson',id)
    if old.get('mode')!='style_rule_only' or old.get('status')!='approved':raise ValueError('Không phải quy tắc văn phong đang áp dụng')
    payload={k:v for k,v in old.items() if k not in ('id','version','digest','reviewer')};payload['status']='revoked'
    return ws.put('lesson',id,payload,reviewer)

def scoped_lessons(ws,kind,relation,profile_id):
    profile_for(profile_id,kind)
    if relation not in RELATIONS:raise ValueError('Quan hệ chưa xác nhận')
    return [x for x in ws.latest('lesson') if x.get('doc_kind')==kind and x.get('status')=='approved' and x.get('scope')=={'relation':relation,'profile':profile_id} and x.get('catalog_digest')==digest(CAT)][:5]

def style_context(ws,kind,relation,profile_id):
    """Read-only editorial guidance passed to local composer; never facts from previous examples."""
    p=profile_for(profile_id,kind)
    if relation not in RELATIONS:raise ValueError('Quan hệ chưa xác nhận')
    approved=scoped_lessons(ws,kind,relation,profile_id)
    guidance=[{'rule':RELATIONS[relation]['guidance']},{'rule':'Dàn ý tham khảo: '+'; '.join(s['title'] for s in p['sections'])+'. Chỉ sử dụng dữ kiện đã xác nhận; không tự điền các mục thiếu.'}]
    return guidance+[{'rule':x['rule']} for x in approved], [{'id':x['id'],'version':x['version'],'digest':x['digest']} for x in approved]

def check_style_context(ws,manifest):
    for r in manifest:
        x=ws.get('lesson',r['id'])
        if x['status']!='approved' or x['version']!=r['version'] or x['digest']!=r['digest']:raise ValueError('Quy tắc văn phong đã đổi; tạo lại đề xuất')
    return True
