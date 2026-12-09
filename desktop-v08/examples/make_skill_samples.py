"""Generate synthetic educational/administrative templates and exercise the skill lifecycle.
Run from project root: python examples/make_skill_samples.py --output ./demo-samples
Not official forms; never put real records in this demonstration.
"""
import argparse,json,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from docx import Document
from openpyxl import Workbook,load_workbook
from core import Workspace
from skill_factory import stage,activate,generate,KINDS

CAT={
 'report':('BÁO CÁO',['Kỳ báo cáo: {{period}}','I. Kết quả','Số lượng: ...','II. Hạn chế','{{limitations}}']),
 'submission':('TỜ TRÌNH',['Nội dung đề nghị: {{proposal}}','I. Sự cần thiết','{{reason}}','II. Nội dung trình','{{details}}']),
 'plan':('KẾ HOẠCH',['Tên hoạt động: {{subject}}','Ngày bắt đầu: ...','Ngày kết thúc: ...','I. Mục đích','{{purpose}}']),
 'decision':('QUYẾT ĐỊNH',['Căn cứ: {{basis}}','Điều 1. Nội dung','{{decision_text}}','Điều 2. Hiệu lực','Ngày ban hành: ...']),
 'form':('BIỂU MẪU',['Tên: {{name}}','Số lượng: ...','Ghi chú: {{note}}']),
 'lesson':('GIÁO ÁN',['Tên chủ đề giáo dục: {{topic}}','I. Mục tiêu học tập','{{objectives}}','II. Nội dung','{{content}}','III. Đánh giá','{{assessment}}'])}

def main(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True);samples=root/'templates';samples.mkdir();out=root/'drafts';out.mkdir()
    w=Workspace(root/'workspace');results=[]
    try:
        for k,(title,lines) in CAT.items():
            p=samples/(k+'.docx');d=Document();d.add_heading(title,0)
            for line in lines:d.add_paragraph(line)
            d.save(p);s=stage(w,k,p,'Synthetic reviewer',permitted=True);r=w.get('skill',k);assert r['profile']['kind']==k
            a=activate(w,k,s['version'],'Synthetic reviewer',k,approved=True,clean_template=True);pr=w.get('skill',k)['profile']
            values={f['id']:{'text':'Thông tin giả lập mới','integer':12,'decimal':2.5,'date':'2026-12-07','boolean':True}[f['type']] for f in pr['fields']}
            dest=generate(w,k,a['version'],values,out,'Synthetic reviewer',confirmed=True);assert (dest/'draft.docx').exists()
            results.append({'kind':k,'fields':len(pr['fields']),'constraints':len(pr['constraints']),'rules':len(pr['rules']),'generated_tests':len(w.get('skill',k)['tests']),'result':'passed'})
        p=samples/'form.xlsx';b=Workbook();s=b.active;s.title='Form';s.append(['BIỂU MẪU']);s.append(['Số lượng A','{{count_a}}']);s.append(['Số lượng B','{{count_b}}']);s.append(['Tổng','=SUM(B2:B3)']);b.save(p);b.close()
        st=stage(w,'excel',p,'Synthetic reviewer',permitted=True);a=activate(w,'excel',st['version'],'Synthetic reviewer','form',extra_tests=[{'id':'known_total','values':{'count_a':4,'count_b':6},'expect':'pass','calculated':{'Form!B4':10}}],approved=True,clean_template=True)
        dest=generate(w,'excel',a['version'],{'count_a':12,'count_b':8},out,'Synthetic reviewer',confirmed=True);b=load_workbook(dest/'draft.xlsx');assert b['Form']['B4'].value==20;b.close();pr=w.get('skill','excel')['profile'];results.append({'kind':'form_xlsx','fields':len(pr['fields']),'constraints':len(pr['constraints']),'rules':len(pr['rules']),'generated_tests':len(w.get('skill','excel')['tests']),'calculated_total':20,'result':'passed'})
    finally:w.close()
    (root/'results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(results,ensure_ascii=False,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);main(p.parse_args().output)
