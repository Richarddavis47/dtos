from pathlib import Path
from xml.sax.saxutils import escape
import csv
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,PageBreak,KeepTogether
root=Path('.')
for n,name in [('D','DejaVuSans'),('B','DejaVuSans-Bold')]:
    pdfmetrics.registerFont(TTFont(n,'/usr/share/fonts/truetype/dejavu/'+name+'.ttf'))
pdfmetrics.registerFontFamily('D',normal='D',bold='B')
green='#086555'
ink='#142940'
def style(n,font,size,leading,color,after=6,before=0,keep=False):
    return ParagraphStyle(n,fontName=font,fontSize=size,leading=leading,textColor=colors.HexColor(color),spaceAfter=after,spaceBefore=before,keepWithNext=keep,splitLongWords=True,allowWidows=False,allowOrphans=False)
title=style('title','B',23,29,ink,10,6,True)
h2=style('h2','B',16,21,green,8,13,True)
h3=style('h3','B',12,16,ink,6,9,True)
body=style('body','D',10,14.5,ink,8)
small=style('small','D',8.5,12,ink,6)
tag=style('tag','B',9,13,green,4,5,True)
def frame(c,d):
    w,h=A4
    c.setFillColor(colors.HexColor(ink)); c.setFont('B',8.5)
    c.drawString(43,h-32,'DTOS     /     FRANCHISE RESEARCH')
    c.setFillColor(colors.HexColor(green))
    c.drawRightString(w-43,h-32,'PHASE 7B     •     HISTORICAL BASELINE')
    c.setStrokeColor(colors.HexColor('#9ac9bb'));c.line(43,h-42,w-43,h-42)
    c.setFont('D',8);c.drawString(43,28,'22 DEC 2026     /     RELEASED BUILD 2360     /     SIMULATED WINDOWS')
    c.drawRightString(w-43,28,'DTOS     /     '+str(d.page))
def fmt(s):
    chunks=escape(s).split('**')
    return ''.join(('<b>'+p+'</b>' if i%2 else p) for i,p in enumerate(chunks))
story=[]
def md(file):
    for row in Path(file).read_text().splitlines():
        if not row:continue
        sty=body
        for k,v in [('### ',h3),('## ',h2),('# ',title)]:
            if row.startswith(k):
                sty=v;row=row[len(k):];break
        story.append(Paragraph(fmt(row.replace('- ','• ',1) if row.startswith('- ') else row),sty))
md('REPORT.md')
story.append(PageBreak())
story.append(Paragraph('Individual football reviews',title))
story.append(Paragraph('All visible choices, plus one previous choice withheld on timing. Numbers follow the original review order. Each pair shows the customer first and the partner second. Matchup, weekly and playoff changes overlap.',body))
def rows(f):
    return list(csv.DictReader(open(f)))
for r in sorted(rows('build-2360-individual-review.csv')+rows('withdrawn-2359.csv'),key=lambda a:int(a['review_no'])):
    import json
    n=json.loads(r['values']); e=json.loads(r['effects'])
    def points(a):return ' / '.join(f'{x:+.2f}' if x!=None else '?' for x in a)
    lab=r['review_no']+'    '+r['league']+'    •    '+r['seller']+' → '+r['buyer']+'    •    '+(r['independent_7b'] if r['position_after'] else 'Wait • withdrawn')
    money=f"Market {n['sent']:.0f} → {n['received']:.0f}"
    calc=money+'     Now '+points([e.get('active'),e.get('partner')])+'     Weekly '+points(json.loads(r['weekly']))+'     Playoffs '+points(json.loads(r['playoff']))
    story.append(KeepTogether([Paragraph(fmt(lab),tag),Paragraph('<b>'+fmt(r['give']+' for '+r['receive'])+'</b>',body),Paragraph(fmt(calc),small),Paragraph(fmt(r['reason_7b']),body),Spacer(1,6)]))
story.append(PageBreak());md('STATUS.md')
doc=SimpleDocTemplate('DTOS-7B-preflight.pdf',pagesize=A4,topMargin=51,bottomMargin=46,leftMargin=37,rightMargin=37,title='DTOS Phase 7B • Build 2360 trade efficiency',author='DTOS research')
doc.build(story,onFirstPage=frame,onLaterPages=frame)
