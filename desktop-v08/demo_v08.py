"""Synthetic, non-official six-kind linked dossier and Excel calculation example."""
from pathlib import Path
import json
from docx import Document
from docx.shared import Mm,Pt
from openpyxl import Workbook
from core import confirm_row
from skill_factory import stage,activate
from multi_review import prepare_review,empty_review,save_review
from suite_v08 import propose_graph,propose_rules,save_graph,bundle_candidates,export_bundle,verify_bundle,graph_view

# Original synthetic samples; no copied official forms or real records.
SAMPLES={
 'report':('BÁO CÁO', [('Chủ đề','{{topic}}'),('I. Phạm vi','{{period}}'),('II. Kết quả','{{result}}'),('Tổng số lượng','{{total_amount}}'),('III. Hạn chế','{{limitations}}'),('IV. Kiến nghị','{{recommendation}}')]),
 'submission':('TỜ TRÌNH',[('Chủ đề','{{topic}}'),('I. Sự cần thiết','{{necessity}}'),('II. Căn cứ tham khảo','{{basis}}'),('III. Nội dung trình','{{proposal}}'),('IV. Hồ sơ kèm theo','{{attachments}}')]),
 'plan':('KẾ HOẠCH',[('Chủ đề','{{topic}}'),('I. Mục tiêu','{{objective}}'),('Ngày bắt đầu','...'),('Ngày kết thúc','...'),('II. Nội dung','{{plan_content}}'),('III. Trách nhiệm','{{responsibility}}')]),
 'decision':('QUYẾT ĐỊNH',[('Chủ đề','{{topic}}'),('Căn cứ tham khảo','{{basis}}'),('Điều 1. Nội dung dự kiến','{{decision_text}}'),('Điều 2. Hiệu lực dự kiến','{{effect}}'),('Điều 3. Trách nhiệm thi hành dự kiến','{{responsibility}}')]),
 'form':('BIỂU MẪU',[('Chủ đề','{{topic}}'),('Số lượng tiếp nhận','...'),('Số lượng đã giải quyết','...'),('Số lượng còn lại','...'),('Ghi chú','{{note}}')]),
 'lesson':('GIÁO ÁN',[('Chủ đề','{{topic}}'),('I. Mục tiêu học tập','{{objective}}'),('II. Nội dung giáo dục','{{lesson_content}}'),('III. Phương pháp','{{method}}'),('IV. Thời lượng','{{duration}}'),('V. Đánh giá','{{assessment}}')]),
}

def templates(root):
    root=Path(root)
    if root.exists() and any(root.iterdir()):raise ValueError('Choose an empty synthetic template directory')
    root.mkdir(parents=True,exist_ok=True);out={}
    for k,(title,rows) in SAMPLES.items():
        p=root/(k+'.docx');d=Document();s=d.sections[0];s.page_width=Mm(210);s.page_height=Mm(297);s.left_margin=Mm(30);s.right_margin=Mm(20);s.top_margin=s.bottom_margin=Mm(20);d.styles['Normal'].font.name='Times New Roman';d.styles['Normal'].font.size=Pt(13)
        d.add_heading(title,0);d.add_paragraph('Mẫu minh họa giả lập - không phải mẫu chính thức')
        for a,b in rows:d.add_paragraph(a+': '+b)
        d.save(p);out[k]=p
    p=root/'statistics.xlsx';w=Workbook();s=w.active;s.title='Form';s.append(['BIỂU MẪU']);s.append(['Nhóm A','{{count_a}}']);s.append(['Nhóm B','{{count_b}}']);s.append(['Tổng','=SUM(B2:B3)']);w.save(p);w.close();out['statistics']=p
    return out

def demo(ws,root,as_of='2026-12-09'):
    root=Path(root);r='Synthetic reviewer';tag='Demo'+__import__('uuid').uuid4().hex[:8];files=templates(root);skill_ids=[]
    for k,p in files.items():
        id=tag+'_'+k;skill_ids.append(id);st=stage(ws,id,p,r,permitted=True)
        extra=[{'id':'known_total','values':{'count_a':7,'count_b':5},'expect':'pass','calculated':{'Form!B4':12}}] if k=='statistics' else []
        activate(ws,id,st['version'],r,'form' if k=='statistics' else k,extra_tests=extra,approved=True,clean_template=True)
    case,_=ws.create_case('Hồ sơ giáo dục hành chính giả lập',r)
    incoming=root/'incoming.txt';incoming.write_text('Yêu cầu báo cáo kết quả khảo sát.\nYêu cầu lập kế hoạch phổ biến nội quy.',encoding='utf-8')
    facts=root/'facts.txt';facts.write_text('topic: Phổ biến quy trình văn thư giả lập\ncount a: 7\ncount b: 5\nSố lượng tiếp nhận: 20\nSố lượng đã giải quyết: 12\nNgày bắt đầu: 2026-12-09\nNgày kết thúc: 2026-12-12\nKết quả: 12 phiếu giả lập',encoding='utf-8')
    for id,path,role in [(tag+'I',incoming,'incoming'),(tag+'F',facts,'facts')]:ws.import_source(path,id,r,approved=True,role=role)
    ws.snapshot(case,[tag+'I',tag+'F'],r);p=prepare_review(ws,case,as_of);cfg=empty_review(p)
    for a,d in cfg['decisions'].items():d.update(status='action',reason='Synthetic reviewed requirement',kinds=p['anchors'][a]['suggested'])
    save_review(ws,p,cfg,r,confirmed=True)
    from multi_review import inspect_review
    rows=inspect_review(ws,p,cfg)['rows'];ev=next(a['ref'] for a in p['anchors'].values() if a['ref']['quote']=='Kết quả: 12 phiếu giả lập')
    rows=[confirm_row(x,'Đã đối chiếu 12 phiếu giả lập.' if 'báo cáo' in x['requirement'] else 'Đề xuất nội dung phổ biến quy trình văn thư (giả lập).',[ev],r,ws,as_of) for x in rows]
    g=propose_graph(ws,skill_ids);kinds={a:s['skill']['id'].split('_')[-1] for a,s in g['nodes'].items()};alias={k:a for a,k in kinds.items()}
    # Report results and plan content must come from their respective reviewed matrix subset.
    for doc,field in [('report','result'),('plan','plan_content')]:
        dest=alias[doc]+'.'+field;key=g['bindings'][dest]['shared'];g['bindings'][dest]={'matrix':doc}
        if not any(b.get('shared')==key for b in g['bindings'].values()):g['shared'].pop(key)
    dest=alias['report']+'.total_amount';key=g['bindings'][dest]['shared'];g['bindings'][dest]={'node':alias['statistics'],'field':'calc:Form!B4'};g['shared'].pop(key)
    g['rules']=[x['rule'] for x in propose_rules(g)]
    derived={r['target'] for r in g['rules'] if 'target' in r};values={k:('2026-12-09' if f['type']=='date' else 2 if f['type'] in ('integer','decimal') else True if f['type']=='boolean' else 'Dữ kiện giả lập') for k,f in g['shared'].items() if k not in derived}
    for k,f in g['shared'].items():
        if k in derived:continue
        lab=f['label'];mapping={'count_a':7,'count_b':5,'Số lượng tiếp nhận':20,'Số lượng đã giải quyết':12,'Ngày bắt đầu':'2026-12-09','Ngày kết thúc':'2026-12-12','topic':'Phổ biến quy trình văn thư giả lập'}
        if lab in mapping:values[k]=mapping[lab]
    remaining=next(k for k,f in g['shared'].items() if f['label']=='Số lượng còn lại')
    expected={remaining:'8'}
    matrix={'report':'Synthetic report result','plan':'Synthetic plan content'}
    tests=[{'values':values,'matrix_text':matrix,'expected':expected,'expected_outputs':{alias['report']+'.result':matrix['report'],alias['plan']+'.plan_content':matrix['plan'],alias['report']+'.total_amount':'12'}}]
    save_graph(ws,tag,g,tests,r,approved=True);c=bundle_candidates(ws,tag,case,as_of);entries={}
    for k,v in values.items():
        m=c['fields'][k]
        if m['status']=='candidate':x=m['matches'][0];entries[k]={'value':x['value'],'evidence':x['evidence'],'reason':'Synthetic matching source reviewed'}
        else:entries[k]={'value':v,'reason':'Synthetic manually reviewed input'}
    out=export_bundle(ws,tag,case,as_of,entries,r,confirmed=True,rows=rows);assert verify_bundle(out)
    return {'case':case,'bundle':str(out),'graph_id':tag,'skills':skill_ids,'entries':entries,'rows':rows,'graph':g,'tests':tests,'nodes':len(g['nodes']),'shared_fields':len(g['shared']),'bindings':len(g['bindings']),'rules':len(g['rules']),'file_count':len(list(out.rglob('draft.*'))),'verified':True}
