from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak,KeepTogether,Image
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from xml.sax.saxutils import escape
import re
for k,s in [('D',''),('DB','-Bold')]:pdfmetrics.registerFont(TTFont(k,'/usr/share/fonts/truetype/dejavu/DejaVuSans'+s+'.ttf'))
pdfmetrics.registerFontFamily('D',normal='D',bold='DB',italic='D',boldItalic='DB')
W,H=A4
def style(size,lead,**kwargs):return ParagraphStyle(str(size),fontName=kwargs.pop('font','D'),fontSize=size,leading=lead,textColor=HexColor(kwargs.pop('color','#203547')),spaceAfter=kwargs.pop('after',7),splitLongWords=1,**kwargs)
title=style(23,29,font='DB',color='#13283E',after=15)
h2=style(17,21,font='DB',color='#0E665E',spaceBefore=11,keepWithNext=True)
h3=style(12,16,font='DB',spaceBefore=8,keepWithNext=True)
body=style(9.15,13.8);small=style(8,11.35,after=0);white=style(8,11.35,after=0,font='DB',color='#ffffff')
def txt(l):return re.sub(r'\*\*(.*?)\*\*',r'<b>\1</b>',escape(l.replace(chr(96),'')))
def decorate(c,d):
 c.setFillColor(HexColor('#112A3C'));c.rect(0,H-40,W,40,fill=1,stroke=0)
 c.setFillColor(HexColor('#7FE3BF'));c.setFont('DB',9);c.drawString(39,H-25,'DTOS     /     DYNASTY RESEARCH     +     6F')
 c.setFillColor(HexColor('#FFFFFF'));c.setFont('D',8);c.drawRightString(W-39,H-25,'CANDIDATE    2359      •      21 DEC 2026')
 c.setFillColor(HexColor('#637987'));c.setFont('D',8);c.drawString(39,22,'Independent assessment    /    no production changes');c.drawRightString(W-39,22,str(d.page))
def table(mat):
 n=len(mat[0]);w=[.25,.37,.38] if n==3 else [.20,.20,.60] if False else [.19,.81] if n==2 else [1/n]*n
 t=Table([[Paragraph(txt(s),small if i else white) for s in r] for i,r in enumerate(mat)],colWidths=[(W-88)*v for v in w],repeatRows=1,splitByRow=1)
 t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),HexColor('#174354')),('ROWBACKGROUNDS',(0,1),(-1,-1),[HexColor('#EAF3F1'),HexColor('#F5F8FA')]),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),6)]));return t
doc=SimpleDocTemplate("DTOS-6F.pdf",pagesize=A4,rightMargin=38,leftMargin=38,topMargin=55,bottomMargin=39,title="DTOS • Can a dynasty manager trust the advice?",author="DTOS independent study")
flow=[];mat=[]
for l in Path("final-report.md").read_text().splitlines()+['']:
 l=l.strip()
 if l.startswith('|'):
    if not set(l)<=set('|- :'):mat.append([x.strip() for x in l.strip('|').split('|')])
    continue
 if mat:flow.extend([table(mat),Spacer(1,8)]);mat=[]
 if not l:continue
 if l=='---':flow.append(PageBreak());continue
 st=title if l.startswith('# ') else h2 if l.startswith('## ') else h3 if l.startswith('### ') else body
 flow.append(Paragraph(txt(re.sub('^#+ ','',l).replace('- **','• **') if l.startswith('- ') or l.startswith('#') else l),st))
flow.extend([PageBreak(),Paragraph('Phone evidence',h2),Paragraph('Authenticated disposable Chromium • 390 CSS pixels. The seller objection is visible twice across the negotiation detail. The original five prices survive navigation.',body)])
photos=[]
for n in ['manual-390-returned-prices','negotiation-390','negotiation-costs-390']:
 im=Image('shots/'+n+'.jpg');im.drawHeight*=162/im.drawWidth;im.drawWidth=162;photos.append(im)
flow.append(Table([photos],colWidths=[169]*3));flow.append(Spacer(1,18));flow.append(Paragraph('The evidence ZIP includes the four My Team formats, original failed attempt, successful navigation and independent comparison tables. Screen examples use small fixture rosters. No signed-in production or physical iPhone testing.',body))
doc.build(flow,onFirstPage=decorate,onLaterPages=decorate)
