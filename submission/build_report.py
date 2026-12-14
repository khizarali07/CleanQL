from pathlib import Path
import re
from xml.sax.saxutils import escape
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Preformatted, KeepTogether, Image

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'submission'/'CleanQL_Report.md'
OUTPUT=ROOT/'submission'/'output'/'pdf'/'CleanQL_Report.pdf'
LOGO=ROOT/'submission'/'assets'/'fast_logo_color.png'
lines=SOURCE.read_text(encoding='utf-8').splitlines()
font_dir=Path('C:/Windows/Fonts')
pdfmetrics.registerFont(TTFont('Arial',str(font_dir/'arial.ttf')))
pdfmetrics.registerFont(TTFont('Arial-Bold',str(font_dir/'arialbd.ttf')))
pdfmetrics.registerFont(TTFont('Arial-Italic',str(font_dir/'ariali.ttf')))
pdfmetrics.registerFont(TTFont('Consolas',str(font_dir/'consola.ttf')))
black=colors.black
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='CoverTitle',fontName='Arial-Bold',fontSize=32,leading=39,alignment=1,textColor=black,spaceAfter=10))
styles.add(ParagraphStyle(name='CoverSub',fontName='Arial',fontSize=17,leading=22,alignment=1,textColor=black,spaceAfter=20))
styles.add(ParagraphStyle(name='CoverInfo',fontName='Arial',fontSize=12,leading=18,alignment=1,textColor=black,spaceAfter=7))
styles.add(ParagraphStyle(name='Body',fontName='Arial',fontSize=12,leading=16,spaceAfter=7,textColor=black,splitLongWords=True))
styles.add(ParagraphStyle(name='Section',fontName='Arial-Bold',fontSize=19,leading=23,spaceBefore=9,spaceAfter=7,textColor=black,keepWithNext=True))
styles.add(ParagraphStyle(name='Subsection',fontName='Arial-Bold',fontSize=15.5,leading=19,spaceBefore=7,spaceAfter=5,textColor=black,keepWithNext=True))
styles.add(ParagraphStyle(name='Table',fontName='Arial',fontSize=11.2,leading=14.4,spaceAfter=0,textColor=black,splitLongWords=True))
styles.add(ParagraphStyle(name='TableHeader',fontName='Arial-Bold',fontSize=11.2,leading=14.4,spaceAfter=0,textColor=black,splitLongWords=True))
styles.add(ParagraphStyle(name='CoverTable',fontName='Arial',fontSize=12.5,leading=16,spaceAfter=0,textColor=black,splitLongWords=True))
styles.add(ParagraphStyle(name='CoverTableHeader',fontName='Arial-Bold',fontSize=12.5,leading=16,spaceAfter=0,textColor=black,splitLongWords=True))
styles.add(ParagraphStyle(name='CodeClean',fontName='Consolas',fontSize=10.8,leading=14.3,leftIndent=8,rightIndent=4,spaceBefore=3,spaceAfter=8,textColor=black))
styles.add(ParagraphStyle(name='BNFClean',fontName='Consolas',fontSize=12.2,leading=15.8,leftIndent=8,rightIndent=2,spaceBefore=4,spaceAfter=8,textColor=black))
styles.add(ParagraphStyle(name='Reference',fontName='Arial',fontSize=9.8,leading=12.2,spaceAfter=3.5,textColor=black,splitLongWords=True))

def markup(s):
 s=escape(s)
 s=re.sub(r'`([^`]+)`',r'<font name="Consolas">\1</font>',s)
 s=re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',s)
 s=re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)',r'<i>\1</i>',s)
 return s

def rows_at(start):
 out=[]; i=start
 while i<len(lines) and lines[i].startswith('|'):
  row=[x.strip() for x in lines[i].strip('|').split('|')]
  if not all(re.fullmatch(r':?-{3,}:?',x) for x in row): out.append(row)
  i+=1
 return out,i

def table(rows,widths,cover=False):
 data=[]
 for r,row in enumerate(rows):
  style=('CoverTableHeader' if r==0 else 'CoverTable') if cover else ('TableHeader' if r==0 else 'Table')
  data.append([Paragraph(markup(c),styles[style]) for c in row])
 t=Table(data,colWidths=widths,hAlign='LEFT',repeatRows=0)
 padding=10 if cover else 6
 t.setStyle(TableStyle([
  ('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),padding),('RIGHTPADDING',(0,0),(-1,-1),padding),
  ('TOPPADDING',(0,0),(-1,-1),padding),('BOTTOMPADDING',(0,0),(-1,-1),padding),
  ('GRID',(0,0),(-1,-1),0.5,black)
 ]))
 return t

# White cover with the original blue FAST mark.
team_i=next(i for i,x in enumerate(lines) if x.startswith('| Team member'))
team,after_team=rows_at(team_i)
story=[Spacer(1,.35*inch),Image(str(LOGO),width=2.05*inch,height=1.7*inch,kind='proportional'),Spacer(1,.3*inch),Paragraph('CleanQL',styles['CoverTitle']),Paragraph('A Small Language for CSV Data Cleaning',styles['CoverSub'])]
for label in ('Course:','Domain:','Submitted to:'):
 line=next(x for x in lines if x.startswith('**'+label+'**'))
 story.append(Paragraph(markup(line.replace('**','')),styles['CoverInfo']))
story.extend([Spacer(1,.48*inch),table(team,[3.47*inch,3.47*inch],True),Spacer(1,.45*inch),__import__('reportlab.platypus',fromlist=['PageBreak']).PageBreak()])

start=next(i for i,x in enumerate(lines) if x.startswith('## 1. Introduction'))
i=start; in_code=False; code_lines=[]; current_sub=''; pending_heading=None
while i<len(lines):
 line=lines[i]
 if not line.strip(): i+=1; continue
 if line.startswith('```'):
  if not in_code:
   in_code=True; code_lines=[]
   code_style=styles['BNFClean'] if current_sub.startswith('4.2') else styles['CodeClean']
  else:
   block=Preformatted('\n'.join(code_lines),code_style,maxLineLength=100)
   story.append(KeepTogether([block])); in_code=False
  i+=1; continue
 if in_code:
  code_lines.append(line); i+=1; continue
 if line.startswith('|'):
  data,i=rows_at(i)
  if len(data[0])==3:
   widths=[1.83*inch,2.54*inch,2.54*inch]
  elif len(data[0])==2:
   widths=[2.5*inch,4.44*inch]
  else:
   widths=[3.47*inch]*len(data[0])
  content=table(data,widths)
  story.append(KeepTogether(pending_heading+[content]) if pending_heading else KeepTogether([content]))
  pending_heading=None
  story.append(Spacer(1,6)); continue
 if line.startswith('### '):
  current_sub=line[4:]
  if line.startswith('### 4.3'):
   heading=Paragraph(markup(line[4:]),styles['Subsection']);i+=1
   while i<len(lines) and not lines[i].strip():i+=1
   intro=Paragraph(markup(lines[i]),styles['Body']);i+=1
   while i<len(lines) and not lines[i].strip():i+=1
   if i>=len(lines) or not lines[i].startswith('```'):raise ValueError('Usage code missing')
   i+=1;code=[]
   while i<len(lines) and not lines[i].startswith('```'):code.append(lines[i]);i+=1
   i+=1
   story.append(KeepTogether([heading,intro,Preformatted('\n'.join(code),styles['CodeClean'],maxLineLength=100)]));continue
  if line.startswith('### 4.2'):
   heading=Paragraph(markup(line[4:]),styles['Subsection']);i+=1
   while i<len(lines) and not lines[i].strip():i+=1
   intro=Paragraph(markup(lines[i]),styles['Body']);i+=1
   while i<len(lines) and not lines[i].strip():i+=1
   if i>=len(lines) or not lines[i].startswith('```'):raise ValueError('BNF block missing')
   i+=1;grammar=[]
   while i<len(lines) and not lines[i].startswith('```'):grammar.append(lines[i]);i+=1
   i+=1
   story.append(KeepTogether([heading,intro,Preformatted('\n'.join(grammar),styles['BNFClean'],maxLineLength=100)]));continue
  subheading=Paragraph(markup(line[4:]),styles['Subsection'])
  if pending_heading:
   pending_heading.append(subheading)
  else:
   pending_heading=[subheading]
  i+=1;continue
 if line.startswith('## '):
  pending_heading=[Paragraph(markup(line[3:]),styles['Section'])];i+=1;continue
 if line.startswith('# '):i+=1;continue
 if line.startswith('**'):
  story.append(Paragraph(markup(line.replace('**','')),styles['Body']));i+=1;continue
 is_ref=any(line.startswith(x) for x in ('Cingolani,','Foidl,','Heltweg,','Kandel,','New York City Taxi'))
 para=Paragraph(markup(line),styles['Reference'] if is_ref else styles['Body'])
 story.append(KeepTogether(pending_heading+[para]) if pending_heading else KeepTogether([para]))
 pending_heading=None;i+=1

def footer(canvas,doc):
 canvas.saveState();canvas.setFont('Arial',9);canvas.setFillColor(black);canvas.drawCentredString(letter[0]/2,.35*inch,str(doc.page));canvas.restoreState()
OUTPUT.parent.mkdir(parents=True,exist_ok=True)
doc=SimpleDocTemplate(str(OUTPUT),pagesize=letter,leftMargin=.78*inch,rightMargin=.78*inch,topMargin=.62*inch,bottomMargin=.62*inch,title='CleanQL Project Report',author='CleanQL Team')
doc.build(story,onFirstPage=footer,onLaterPages=footer)
print('Created',OUTPUT)

