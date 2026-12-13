"""Export actual saved report data, escaping spreadsheet formula injection."""
import csv,io,json
from xml.sax.saxutils import escape

def rows(report):
    yield ['Section','Finding','Evidence / URL']
    yield ['Company',report.get('company',''),report.get('region','')]
    yield ['Summary',report.get('summary',''),'']
    for c in report.get('competitors',[]):yield ['Competitor',c.get('name','')+' — '+c.get('reason',''),str(c.get('source_ids',[]))]
    for s in report.get('sources',[]):yield ['Source',s.get('title','')+' — '+s.get('excerpt',''),s.get('url','')]
    for l in report.get('limitations',[]):yield ['Limitation',l,'']
    for f in report.get('findings',[]):yield [f['kind'],f['hypothesis']+' | Action: '+f['action']+' | Validate: '+f['validation'],json.dumps(f['evidence'],ensure_ascii=False)]
def safe(s):
    s=str(s);return "'"+s if s.lstrip().startswith(('=','+','-','@')) or s.startswith(('\t','\r','\n')) else s

def export(report,fmt):
    data=list(rows(report));b=io.BytesIO()
    if fmt=='csv':
        t=io.StringIO();csv.writer(t).writerows([[safe(v) for v in row] for row in data]);return t.getvalue().encode('utf-8-sig'),'text/csv'
    if fmt=='xlsx':
        from openpyxl import Workbook
        from openpyxl.styles import Font,PatternFill,Alignment
        w=Workbook();s=w.active;s.title='Research';s.freeze_panes='B2'
        for row in data:s.append([safe(v) for v in row])
        for cell in s[1]:cell.font=Font(bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='312E55')
        for col,width in zip('ABC',[24,85,65]):s.column_dimensions[col].width=width
        for row in s.iter_rows(min_row=2):
            for cell in row:cell.alignment=Alignment(wrap_text=True,vertical='top')
        w.save(b);return b.getvalue(),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    if fmt=='pdf':
        from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
        from reportlab.lib.styles import getSampleStyleSheet
        styles=getSampleStyleSheet();story=[Paragraph('RivalIQ | Research brief',styles['Title'])]
        for section,value,evidence in data[1:]:
            story.extend([Paragraph(escape(str(section)),styles['Heading3']),Paragraph(escape(str(value)),styles['BodyText']),Paragraph(escape(str(evidence)),styles['BodyText']),Spacer(1,8)])
        SimpleDocTemplate(b).build(story);return b.getvalue(),'application/pdf'
    raise ValueError('Unsupported format')
