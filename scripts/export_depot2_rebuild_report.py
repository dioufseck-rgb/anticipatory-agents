"""Export a Markdown study report to PDF; no network access. Requires reportlab."""
from pathlib import Path
import html,re,sys
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,Image,PageBreak
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

def export(source,destination):
    source,destination=Path(source),Path(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    font=Path('/usr/share/fonts/truetype/dejavu')
    body,bold='Helvetica','Helvetica-Bold'
    if font.exists():
        for name,file in [('Body','DejaVuSans.ttf'),('Body-Bold','DejaVuSans-Bold.ttf')]:
            pdfmetrics.registerFont(TTFont(name,str(font/file)))
        pdfmetrics.registerFontFamily('Body',normal='Body',bold='Body-Bold')
        body,bold='Body','Body-Bold'
    navy=colors.HexColor('#17384d')
    styles={'p':ParagraphStyle('p',fontName=body,fontSize=9,leading=13,spaceAfter=7),
            'cell':ParagraphStyle('cell',fontName=body,fontSize=7.5,leading=10.5),
            'head':ParagraphStyle('head',fontName=bold,fontSize=7.5,leading=10.5,textColor=colors.white),
            'list':ParagraphStyle('list',fontName=body,fontSize=9,leading=13,leftIndent=12,firstLineIndent=-9,spaceAfter=6),
            'code':ParagraphStyle('code',fontName='Courier',fontSize=7,leading=10,spaceAfter=5)}
    for k,size,lead in [(1,21,26),(2,13,17),(3,10.5,14)]:
        styles['h'+str(k)]=ParagraphStyle('h'+str(k),fontName=bold,fontSize=size,leading=lead,spaceBefore=12,spaceAfter=7,textColor=navy,keepWithNext=True)
    def inline(text):
        for ch in ('\u2011','\u2013','\u2014','\u2212'):text=text.replace(ch,'-')
        text=html.escape(text)
        text=re.sub(r'\[([^\]]+)\]\((https?://[^)]+)\)',r'<link href="\2" color="#176184">\1</link>',text)
        text=re.sub(r'`([^`]+)`',r'<font name="Courier">\1</font>',text)
        return re.sub(r'\*\*([^*]+)\*\*',r'<b>\1</b>',text)
    lines=source.read_text().splitlines();story=[];i=0
    while i<len(lines):
        line=lines[i]
        if not line.strip():i+=1;continue
        if line.strip()=='<!-- pagebreak -->':story.append(PageBreak());i+=1;continue
        picture=re.fullmatch(r'!\[([^\]]*)\]\(([^)]+)\)',line.strip())
        if picture:
            img=Image(str((source.parent/picture.group(2)).resolve()))
            img.drawHeight=img.imageHeight*528/img.imageWidth;img.drawWidth=528
            story.extend([img,Spacer(1,8)]);i+=1;continue
        if line.startswith('```'):
            i+=1
            while i<len(lines) and not lines[i].startswith('```'):
                story.append(Paragraph(html.escape(lines[i]).replace(' ','&#160;'),styles['code']));i+=1
            i+=1;continue
        if line.startswith('|'):
            rows=[]
            while i<len(lines) and lines[i].startswith('|'):
                cells=[x.strip() for x in lines[i].strip('|').split('|')]
                if not all(re.fullmatch(r':?-+:?',x) for x in cells):rows.append(cells)
                i+=1
            n=len(rows[0]);first=120 if n<6 else 92
            widths=[first]+[(528-first)/(n-1)]*(n-1) if n>1 else [528]
            table=Table([[Paragraph(inline(c),styles['head' if j==0 else 'cell']) for c in row] for j,row in enumerate(rows)],colWidths=widths,repeatRows=1,hAlign='LEFT')
            table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),navy),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.HexColor('#f1f5f6'),colors.white]),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
            story.extend([table,Spacer(1,9)]);continue
        if line.startswith('#'):
            level=min(3,len(line)-len(line.lstrip('#')));story.append(Paragraph(inline(line.lstrip('#').strip()),styles['h'+str(level)]));i+=1;continue
        if line.startswith('- ') or re.match(r'^\d+\. ',line):
            story.append(Paragraph('&#8226; '+inline(line[2:]) if line.startswith('- ') else inline(line),styles['list']));i+=1;continue
        block=[line];i+=1
        while i<len(lines) and lines[i].strip() and not lines[i].startswith(('#','|','```','- ')) and not re.match(r'^\d+\. ',lines[i]):block.append(lines[i]);i+=1
        story.append(Paragraph(inline(' '.join(block)),styles['p']))
    def page(canvas,doc):
        canvas.setFont(body,7);canvas.setFillColor(colors.HexColor('#4f5e66'))
        canvas.drawString(42,767,'DEPOT-2 RECONSTRUCTION | OFFLINE REVIEW');canvas.drawRightString(570,25,str(doc.page))
        canvas.setStrokeColor(colors.HexColor('#ccd5da'));canvas.line(42,35,570,35)
    SimpleDocTemplate(str(destination),pagesize=(612,792),rightMargin=42,leftMargin=42,topMargin=42,bottomMargin=45,title=lines[0].lstrip('# '),author='Mamadou D. Seck').build(story,onFirstPage=page,onLaterPages=page)
    return destination

if __name__=='__main__':print(export(sys.argv[1],sys.argv[2]))
