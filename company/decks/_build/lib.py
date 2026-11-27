"""Shared design kit for the Rohini AI decks (python-pptx). Palette comes from the logo."""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.oxml.ns import qn
import math, os
from lxml import etree

A = os.path.join(os.path.dirname(__file__), 'assets')
def C(h): return RGBColor.from_string(h.lstrip('#'))
INK='0F2623'; INK2='15332F'; DEEP='0B1A19'; TEAL='0E7C73'; MINT='2CC5B7'; AMBER='E39A1D'; GOLD='F3B84D'
PAPER='F5F7F6'; WHITE='FFFFFF'; MUTE='5B706C'; MUTE_D='9DB5B0'; LINE='D5DEDC'; RED='D1495B'; SOFT='E6F1EF'; SOFTAMB='FCF1DC'
FONT='Arial'
W,H=13.333,7.5

def new_deck():
    p=Presentation(); p.slide_width=Inches(W); p.slide_height=Inches(H); return p

def blank(prs, bg=PAPER):
    s=prs.slides.add_slide(prs.slide_layouts[6])
    f=s.background.fill; f.solid(); f.fore_color.rgb=C(bg); return s

def notes(s, text): s.notes_slide.notes_text_frame.text=text

def rect(s,x,y,w,h,fill=None,line=None,lw=1,rad=None,shape=None,alpha=None,rot=0):
    sh=s.shapes.add_shape(shape or (MSO_SHAPE.ROUNDED_RECTANGLE if rad else MSO_SHAPE.RECTANGLE),Inches(x),Inches(y),Inches(w),Inches(h))
    if rad and (shape is None): sh.adjustments[0]=min(0.5, rad/min(w,h))
    if fill: 
        sh.fill.solid(); sh.fill.fore_color.rgb=C(fill)
        if alpha is not None:
            sf=sh.fill._xPr.find(qn('a:solidFill'))[0]; a=etree.SubElement(sf,qn('a:alpha')); a.set('val',str(int(alpha*1000)))
    else: sh.fill.background()
    if line: sh.line.color.rgb=C(line); sh.line.width=Pt(lw)
    else: sh.line.fill.background()
    sh.shadow.inherit=False
    sh.rotation=rot
    return sh

def oval(s,x,y,d,fill=None,line=None,lw=1,alpha=None):
    return rect(s,x,y,d,d,fill,line,lw,shape=MSO_SHAPE.OVAL,alpha=alpha)

def line(s,x1,y1,x2,y2,color=MINT,lw=1.5,dash=False,alpha=None):
    c=s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Inches(x1),Inches(y1),Inches(x2),Inches(y2))
    c.line.color.rgb=C(color); c.line.width=Pt(lw)
    if dash:
        ln=c.line._get_or_add_ln(); d=etree.SubElement(ln,qn('a:prstDash')); d.set('val','dash')
    return c

def _bump(z):
    return z+2.5 if z<=10.5 else (z+1.5 if z<=12.5 else (z+0.5 if z<=14 else z))

def text(s,x,y,w,h,t,size=14,bold=False,color=INK,align='l',anchor='t',font=FONT,italic=False,ls=None,spacing=None,wrap=True,bump=True):
    """t can be str, or list of paragraphs; each paragraph str or list of runs (text,{opts})."""
    tb=s.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h)); tf=tb.text_frame; tf.word_wrap=wrap
    tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
    tf.vertical_anchor={'t':MSO_ANCHOR.TOP,'m':MSO_ANCHOR.MIDDLE,'b':MSO_ANCHOR.BOTTOM}[anchor]
    paras=t if isinstance(t,list) else [t]
    for i,p in enumerate(paras):
        para=tf.paragraphs[0] if i==0 else tf.add_paragraph()
        para.alignment={'l':PP_ALIGN.LEFT,'c':PP_ALIGN.CENTER,'r':PP_ALIGN.RIGHT}[align]
        if ls: para.line_spacing=ls
        if spacing is not None and i>0: para.space_before=Pt(spacing)
        runs=p if isinstance(p,list) else [(p,{})]
        for rt,o in runs:
            r=para.add_run(); r.text=rt; f=r.font
            f.name=o.get('font',font); f.size=Pt(_bump(o.get('size',size)) if bump else o.get('size',size)); f.bold=o.get('bold',bold); f.italic=o.get('italic',italic)
            f.color.rgb=C(o.get('color',color))
    return tb

def logo(s,x,y,w,dark=True):
    n='rohini-logo-dark.png' if dark else 'rohini-logo-light.png'
    from PIL import Image
    iw,ih=Image.open(os.path.join(A,n)).size
    s.shapes.add_picture(os.path.join(A,n),Inches(x),Inches(y),Inches(w),Inches(w*ih/iw))
def mark(s,x,y,h,dark=True):
    n='rohini-mark-dark.png' if dark else 'rohini-mark-light.png'
    from PIL import Image
    iw,ih=Image.open(os.path.join(A,n)).size
    s.shapes.add_picture(os.path.join(A,n),Inches(x),Inches(y),Inches(h*iw/ih),Inches(h))

def constellation(s,pts,color=MINT,node=AMBER,lw=1,r=0.07,alpha=45,edges=None,glow=True):
    """Draw the 'Rohini star map': dots joined by thin lines. pts in inches."""
    edges=edges or [(i,i+1) for i in range(len(pts)-1)]
    for a,b in edges:
        c=line(s,pts[a][0],pts[a][1],pts[b][0],pts[b][1],color,lw)
        ln=c.line._get_or_add_ln(); sf=ln.find(qn('a:solidFill'))[0]; al=etree.SubElement(sf,qn('a:alpha')); al.set('val',str(alpha*1000))
    for i,(x,y) in enumerate(pts):
        rr=r*(1.6 if i%3==0 else 1)
        if glow: oval(s,x-rr*2.2,y-rr*2.2,rr*4.4,fill=node,alpha=14)
        oval(s,x-rr,y-rr,rr*2,fill=node)

STAR=[(10.2,0.7),(11.0,1.25),(11.9,0.95),(12.6,1.7),(11.8,2.5),(12.7,3.3),(11.5,3.9)]

def chrome(s,page,total,dark=False,src=None):
    col=MUTE_D if dark else MUTE
    mark(s,0.5,7.0,0.3,dark=dark)
    text(s,0.9,7.07,3,0.25,'Rohini AI  ·  Help your doctor help you',9,color=col,bump=False)
    text(s,W-1.5,7.07,1.0,0.25,f'{page:02d} / {total:02d}',9,color=col,align='r',bump=False)
    if src: text(s,3.9,7.02,W-5.6,0.4,src,8,color=col,align='r',italic=True,bump=False)

def title(s,kicker,head,dark=False,w=9.2,size=30):
    text(s,0.6,0.45,w,0.3,kicker.upper(),11,True,AMBER if not dark else GOLD)
    text(s,0.6,0.78,w,1.2,head,size,True,WHITE if dark else INK,ls=0.95)

def card(s,x,y,w,h,fill=WHITE,line_c=LINE,rad=0.14,shadow=True):
    if shadow: rect(s,x+0.04,y+0.06,w,h,fill='0F2623',rad=rad,alpha=7)
    return rect(s,x,y,w,h,fill,line_c,0.75,rad=rad)

def pill(s,x,y,w,h,t,fill=AMBER,color=INK,size=10,bold=True):
    rect(s,x,y,w,h,fill,rad=h/2)
    text(s,x,y,w,h,t,size,bold,color,align='c',anchor='m')

def big_stat(s,x,y,w,num,label,sub=None,color=TEAL,dark=False,numsize=40):
    text(s,x,y,w,0.8,num,numsize,True,color)
    text(s,x,y+0.75*numsize/40+0.05,w,0.6,label,12,True,WHITE if dark else INK)
    if sub: text(s,x,y+1.15*numsize/40+0.1,w,0.6,sub,9.5,color=MUTE_D if dark else MUTE)

def style_chart(ch,dark=False,legend=False,size=10):
    ch.font.size=Pt(size); ch.font.name=FONT; ch.font.color.rgb=C(MUTE_D if dark else MUTE)
    ch.has_title=False
    ch.has_legend=legend
    if legend:
        ch.legend.position=XL_LEGEND_POSITION.BOTTOM; ch.legend.include_in_layout=False; ch.legend.font.size=Pt(size)
    return ch

def bar_chart(s,x,y,w,h,cats,series,colors,kind='col',dark=False,labels=True,fmt='#,##0',legend=False,gap=60,maxv=None,overlap=None,size=10):
    cd=CategoryChartData(); cd.categories=cats
    for n,v in series: cd.add_series(n,v)
    t={'col':XL_CHART_TYPE.COLUMN_CLUSTERED,'bar':XL_CHART_TYPE.BAR_CLUSTERED,'stack':XL_CHART_TYPE.COLUMN_STACKED}[kind]
    gf=s.shapes.add_chart(t,Inches(x),Inches(y),Inches(w),Inches(h),cd); ch=gf.chart; style_chart(ch,dark,legend,size)
    va=ch.value_axis; va.visible=False; va.has_major_gridlines=False
    if maxv: va.maximum_scale=maxv
    va.minimum_scale=0
    ca=ch.category_axis; ca.format.line.color.rgb=C(LINE if not dark else '2C4A45'); ca.tick_labels.font.size=Pt(size)
    ca.has_major_gridlines=False
    pl=ch.plots[0]; pl.gap_width=gap
    if overlap is not None: pl.overlap=overlap
    for i,sr in enumerate(pl.series):
        sr.format.fill.solid(); sr.format.fill.fore_color.rgb=C(colors[i%len(colors)])
        sr.invert_if_negative=False
    if labels:
        pl.has_data_labels=True; dl=pl.data_labels; dl.number_format=fmt; dl.number_format_is_linked=False
        dl.font.size=Pt(size+1); dl.font.bold=True; dl.font.color.rgb=C(WHITE if dark else INK)
        if kind!='stack': dl.position=XL_LABEL_POSITION.OUTSIDE_END
    return ch

def color_points(ch,colors):
    sr=ch.plots[0].series[0]
    for i,c in enumerate(colors):
        pt=sr.points[i]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb=C(c)

def bullets(s,x,y,w,items,size=13,color=INK,gap=7,dot=AMBER,h=None):
    cur=y
    for it in items:
        oval(s,x,cur+0.07,0.11,fill=dot)
        zz=_bump(size); lines=max(1,math.ceil(len(it if isinstance(it,str) else ''.join(r[0] for r in it))*zz*0.0072/ (w-0.3)))
        text(s,x+0.25,cur,w-0.25,0.3*lines,it if isinstance(it,list) else [it],size,color=color,ls=1.0)
        cur+=0.26*lines*zz/13+gap/72*1.0+0.1
    return cur

def stamp(s,x,y,w,t,sub=None,color=AMBER,rot=-6):
    """A creative 'rubber-stamp' used for the few Hindi words."""
    h=0.62 if not sub else 0.85
    sh=rect(s,x,y,w,h,None,color,2.25,rad=0.1,rot=rot)
    tb=text(s,x,y+0.05,w,h-0.1,[[ (t,{'size':16,'bold':True,'color':color}) ]]+([[ (sub,{'size':8.5,'color':color}) ]] if sub else []),align='c',anchor='m')
    tb.rotation=rot
    return sh

def mock_phone(s,x,y,w,h,dark=True):
    rect(s,x,y,w,h,DEEP if dark else WHITE,'2C4A45' if dark else LINE,2,rad=0.28)
    rect(s,x+w*0.38,y+0.1,w*0.24,0.07,'2C4A45',rad=0.035)
