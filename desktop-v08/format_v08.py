"""Inspect template-specific measurable layout, separate from legal compliance.
Only compare supported document properties; no claim of visual pagination fidelity.
"""
from pathlib import Path
from docx import Document
from openpyxl import load_workbook
from core import validate_docx

def mm(x):return round(x.mm,3) if x is not None else None

def layout(path):
    p=Path(path)
    if p.suffix.lower()=='.docx':
        d=Document(p)
        return {'format':'docx','sections':[{k:mm(getattr(s,k)) for k in ('page_width','page_height','top_margin','bottom_margin','left_margin','right_margin','header_distance','footer_distance')} for s in d.sections],
                'normal_font':d.styles['Normal'].font.name,'normal_size':d.styles['Normal'].font.size.pt if d.styles['Normal'].font.size else None,
                'tables':[[len(row.cells) for row in t.rows] for t in d.tables]}
    if p.suffix.lower()=='.xlsx':
        w=load_workbook(p,data_only=False,keep_links=False)
        try:return {'format':'xlsx','sheets':{s.title:{'merged':sorted(str(x) for x in s.merged_cells.ranges),'widths':{k:v.width for k,v in s.column_dimensions.items()},'heights':{str(k):v.height for k,v in s.row_dimensions.items()},'freeze':s.freeze_panes,'orientation':s.page_setup.orientation,'paper':s.page_setup.paperSize} for s in w if s.title!='DRAFT_REVIEW'}}
        finally:w.close()
    raise ValueError('Only DOCX/XLSX layout inspection')

def compare_layout(template,draft):
    a,b=layout(template),layout(draft)
    return {'same_supported_layout':a==b,'template':a,'draft':b,'status':'measured_subset_only','legal':validate_docx(draft) if b['format']=='docx' else {'complete':False},'limits':'No visual page rendering, signed authority, specialist format verification or dynamic spreadsheet formulas.'}
