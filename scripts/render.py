"""Render a handwritten report from a UTF-8 JSON file."""
from background import load_background, plain_form, suggest
import math,random,json,re,tempfile,argparse
from pathlib import Path
import pymupdf as fitz
import numpy as np
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
from hand_draw_rl import compact_mixed_spaces,draw_hand_alnum,draw_hand_z_bar
from ink_texture import overlay_with_ink_texture
from graphics import Graphics,strings,H
from pen import ASSETS,build,font_id,make
import cv2
from brief import get_style,report_type
# page, top, bottom, preferred size, leading, additional paragraph gap
BOXES={
 'purpose':(1,258,324,14.7,1.54,1.3),
 'principle':(1,366,744,15.5,1.55,7),
 'equipment':(2,108,138,15.4,1.5,3),
 'steps':(2,177,599,15.6,1.6,9),
 'notes':(2,646,688,15.2,1.48,3),
 'process':(3,137,228,15.0,1.49,1),
 'data':(3,264,685,15.1,1.5,4),
 'analysis':(4,144,413,15.5,1.53,6),
 'discussion':(4,449,720,14.3,1.48,3.2)}
def wrap(s,em,limit,tight=False):
    bits=re.findall(r'[A-Za-z0-9]+(?:[+./-][A-Za-z0-9]+)*|.',s)
    out=[]
    while bits:
        line=[]
        length=0
        while bits and length+sum(em[c] for c in bits[0])<=limit:
            word=bits.pop(0)
            length+=sum(em[c] for c in word)+(.235 if word[0].isascii() and word[0].isalnum() else 0)
            line.append(word)
        while line and bits and (bits[0] in '，。；：）”》、.！、？' or line[-1] in '“（《'):
            bits.insert(0,line.pop())
        if not line: raise ValueError('单行放不下 '+bits[0])
        # Avoid splitting a short label or leaving a one-character last line.
        if tight and bits:
            rest=''.join(bits)
            tail=''.join(line)
            bound=10 if len(rest)<=3 else 4
            cut=next((n for n in range(1,min(len(line),bound+1))
                      if line[-n-1] in '，。；' or line[-n] in '“《' and '”' not in tail[-n:]),0)
            if cut and sum(em[c] for c in rest+''.join(line[-cut:]))<=limit:
                bits=line[-cut:]+bits
                line=line[:-cut]
        out.append(''.join(line).strip())
    return out
def vary_rows(rows,box,spacing,style):
    # Separate RNG so the letter shapes, line breaks and figure positions stay intact.
    page,top,bottom,_,_,_=box
    sz=rows[0][1]
    ys=[r[2] for r in rows]
    gaps=[b-a for a,b in zip(ys,ys[1:])]
    if not gaps:return rows
    slack=bottom-ys[-1]-.26*sz
    if len(gaps)==1:
        offsets=[0,spacing.uniform(-.062,.062)*gaps[0]]
    else:
        # Local changes in writing pace. Bound both line pitch and total drift.
        for attempt in range(80):
            dev=[g*spacing.uniform(-.10,.10) for g in gaps]
            dev=[a-sum(dev)/len(dev) for a in dev]
            if max(abs(a)/g for a,g in zip(dev,gaps))>.105:continue
            if min(g+a for a,g in zip(dev,gaps))<1.175*sz:continue
            if np.std(dev)<.04*np.mean(gaps):continue
            if max(abs(np.cumsum(dev)))>sz*.29:continue
            break
        else:dev=[.018*sz*math.sin(j*1.41) for j in range(len(gaps))]
        offsets=[0]+list(np.cumsum(dev))
    # For paired gaps, a large positive swing shortens the next gap.
    # Keep the old level 3 exactly. Limit stronger settings locally in tight fields.
    if style.level!=3:
        moves=np.diff(offsets)
        scaled=[max(g+a*style.amplitude,1.17*sz)-g for a,g in zip(moves,gaps)]
        if len(scaled)>1:
            reduce=max(0,sum(scaled)-max(0,slack))
            available=sum(max(0,v) for v in scaled)
            if reduce and available:
                scaled=[v-min(reduce/available,1)*max(0,v) for v in scaled]
        offsets=[0]+list(np.cumsum(scaled))
    return [(s,z,y+(min(off,max(0,slack)) if j==len(rows)-1 else off),kind)
            for j,((s,z,y,kind),off) in enumerate(zip(rows,offsets))]
def layout(lines,em,box,spacing,style,width=None):
    page,top,bottom,size,lead,gap=box
    target=size*style.scale
    for sz in np.arange(target,min(11.8,target-.05),-.1):
        groups=[wrap(s,em,(width or (450 if style.pitch<6 else 454))/sz,style.pitch<6) for s in lines]
        cnt=sum(map(len,groups))
        dy=min(sz*lead, (bottom-top-1.17*sz-gap*(len(groups)-1))/max(1,cnt-1))
        if (cnt==1 and sz*1.17<=bottom-top) or dy>=sz*1.27:
            y=top+.91*sz
            rows=[]
            for group in groups:
                for i,s in enumerate(group):
                    kind='continuation' if i else 'item' if re.match(r'\d+[.、]',s) else 'paragraph'
                    rows.append((s,sz,y,kind))
                    y+=dy
                y+=gap
            return vary_rows(rows,box,spacing,style)
    raise ValueError('内容超出栏目，请调整文字或另排附页。'+lines[0][:24])
def ink_edges(ch,variant,personal,w,k,slope,h,dy):
    # Compare the actual left/right stroke edges at the same heights.
    paths,_=make(ch,variant,personal)
    matrix=np.array([[w,k],[slope,h]])*.128
    shape=np.zeros((224,192),np.uint8)
    contours=[np.rint(p@matrix+[24,56+dy*128]).astype(np.int32) for p in paths]
    cv2.fillPoly(shape,contours,1)
    mask=shape.any(axis=1)
    left=np.where(mask,shape.argmax(axis=1)-24,999.)
    right=np.where(mask,167-shape[:,::-1].argmax(axis=1),-999.)
    return left,right

def write(c,row,em,rng,counts,spacing,style,local=False):
    line,sz,y,indent=row
    # Thin strokes trim the outline against the white form. Thick strokes
    # expand the contour with rounded joins. Neither changes glyph advances.
    if style.ink:
        c.setLineWidth(abs(style.ink)*sz)
        c.setLineJoin(1)
        c.setStrokeGray(0 if style.ink>0 else 1)
    # Keep the number column fairly close, allow paragraphs to start farther in.
    center,spread={'item':(71,4.8),'paragraph':(79,6.2),'continuation':(74,3.6)}[indent]
    x=center+(rng.random()-.5)*spread*.45+spacing.uniform(-.84,.84)*spread
    if indent=='item':
        item=counts.get('_item',0)
        counts['_item']=item+1
        x=.46*x+.54*(center+random.Random(counts['_anchor']+item).uniform(-5.8,5.8))
    swing=style.amplitude
    x=center+(x-center)*swing
    x=min(x,538-sum(em[q] for q in line)*sz-3)
    x=max(x,62 if style.level>3 else 65)
    if local:x=0.
    pace=spacing.uniform(-.010,.010)
    drift_space=0.
    prev_edge=None
    walk=0.
    tight=style.pitch<6
    ph=rng.random()*math.tau
    drift=rng.uniform(-1.1,1.15)
    for match in re.finditer(r'[A-Za-z0-9]+(?:[.][0-9]+)*[.]?|.',line):
        i=match.start()
        word=match.group()
        eng=word.isascii() and not word.isspace()
        sway=(.52*math.sin(i*.26+ph)+drift*(x-225)/465)*swing
        scatter=min(swing,1.48)
        if eng or word.isspace():prev_edge=None
        if eng:
            x+=.45
            origin=x
            x+=draw_hand_alnum(c,word,x,H-y+sway+.40,font_size=sz*1.018,rng=counts["latin"])
            if word.rstrip('.')=='Z':
                draw_hand_z_bar(c,origin,H-y+sway+.4,.93*sz*em['Z'],sz*.55,rng=np.random.default_rng(37))
            x+=1.05
        elif word.isspace():x+=sz*em[word]
        else:
            ch=word
            variant=counts.get(ch,0)%3 if ch.isalnum() else 0
            counts[ch]=variant+1
            txt=c.beginText()
            if style.ink:txt.setTextRenderMode(2)
            txt.setFont(counts['_fonts'][variant],sz)
            h=1+(rng.uniform(.958,1.042)-1)*scatter
            w=h+rng.uniform(-.037,.031)*scatter
            k=rng.uniform(-.046,.042)*scatter
            slope=rng.uniform(-.041,.044)*scatter
            dy=sway+rng.uniform(-.57,.61)*scatter
            if tight:
                left,right=ink_edges(ch,variant,style.font=="我的字体",w,k,slope,h,dy/sz)
                if prev_edge is not None:
                    # Leave a sliver of paper even where two long strokes meet.
                    delta=max(0.,style.ink)+.029
                    r=math.ceil(delta*128)
                    edge=cv2.dilate(prev_edge[:,None],np.ones((2*r+1,1),np.uint8)).ravel()
                    x=max(x,float(np.max(edge-left))*sz/128+delta*sz)
                prev_edge=right+x*128/sz
            txt.setTextTransform(w,k,slope,h,x,841.92-y+dy)
            txt.textOut(ch)
            c.drawText(txt)
            # A few adjacent characters can come out slightly closer or wider.
            pace=.63*pace+spacing.uniform(-.014,.014)
            change=min(.031,max(-.031,pace+spacing.uniform(-.011,.011)))
            advance=sz*em[ch]*change
            advance=min(1.80-drift_space,max(-1.80-drift_space,advance))
            drift_space+=advance
            base_step=sz*em[ch]
            jitter=rng.uniform(.948,1.044)
            if tight:
                extra=((jitter-1)*base_step+advance)*swing*.58
                x+=base_step+max(-.09*base_step,min(.09*base_step,extra))
            elif style.level==3 and style.pitch==8:
                x+=base_step*jitter+advance
            else:
                # Keep some space on either side of full-width pen strokes.
                factor=swing*(.75 if style.pitch==6 else 1.)
                extra=(base_step*(jitter-1)+advance)*factor
                if style.level>5:
                    # Cap accumulated horizontal drift on high-variance rows.
                    extra=max(-.07*base_step,min(.10*base_step,extra))
                    extra=min(3.8-walk,max(-3.8-walk,extra))
                    walk+=extra
                    x+=base_step+extra
                else:
                    x+=base_step+max(-min(.098,max(.021,style.step-.89))*base_step,extra)
    if not local and x>543: raise ValueError('超出边框 '+line)


    return x


# Comprehensive form, in portrait A4 reading order. Keep its original continuation pages.
COMPREHENSIVE={
 'purpose':(1,248,369,14.7,1.54,1.3),
 'principle':(1,404,733,15.5,1.55,7),
 'principle_more':(2,84,748,15.5,1.55,7),
 'equipment':(3,107,196,15.4,1.50,3),
 'steps':(3,233,748,15.6,1.60,9),
 'steps_more':(4,84,506,15.6,1.60,9),
 'notes':(4,545,686,15.2,1.48,3),
 'process':(5,140,415,15.0,1.49,1),
 'data':(5,451,748,15.1,1.50,4),
 'data_more':(6,84,686,15.1,1.50,4),
 'analysis':(7,109,748,15.5,1.53,6),
 'discussion_analysis':(8,108,227,15.0,1.50,4),
 'conclusion':(8,264,382,15.0,1.50,4),
 'discussion':(8,420,686,14.3,1.48,3.2)}

def render(src,out,seed=597):
    data=json.loads(src.read_text('utf-8-sig'))
    comprehensive=report_type(data.get('report_type',''))=='综合'
    boxes=COMPREHENSIVE if comprehensive else BOXES
    custom = 'background' in data
    regions = {}
    if custom:
        form = load_background(src.parent/data.pop('background'))
        specs = data.pop('regions',None)
        if specs is None:
            specs = [zone for page in form for zone in suggest(page)]
        keys = list(boxes)
        boxes = {}
        for i,zone in enumerate(specs):
            n = zone['page']
            rect = fitz.Rect(zone['rect'])
            if not 1 <= n <= len(form) or rect.is_empty or not form[n-1].rect.contains(rect):
                raise ValueError(f'第{i+1}个区域越界')
            key = zone.get('key', keys[i] if i<len(keys) else f'zone{i+1}')
            if key in boxes or key in ('style','graphics','figures','report_type','title'):
                raise ValueError('重复或保留的区域名 '+key)
            if 'text' in zone:
                data[key] = [t.strip() for t in zone['text'].splitlines() if t.strip()]
            regions[key] = rect
            boxes[key]=(n,rect.y0+3,rect.y1-3,15,1.52,3)
        if not boxes:
            raise ValueError('没有识别到空白区域，请手动框选')
    else:
        form = plain_form(boxes)
    if set(data)-set(boxes)-{'title','figures','style','report_type','graphics'}:raise ValueError('检查栏目名 '+str(set(data)-set(boxes)-{'title','figures','style','report_type','graphics'}))
    style=get_style(data.get('style',{}))
    rng=random.Random(seed)
    spacing=random.Random(seed+341)
    graphics=data.get('graphics',[])
    artist=Graphics(seed)
    if any(b["page"] not in range(1,1+len(form)) for b in graphics):
        raise ValueError("图形页码超出底版")
    groups={k:[compact_mixed_spaces(t) for t in data.get(k,[])] for k in boxes}
    assert all(isinstance(a,list) and all(isinstance(s,str) and s and '\n' not in s for s in a) for a in groups.values())

    if not custom and len(form)!=max(v[0] for v in boxes.values()):raise ValueError('报告类型与底版页数不符')
    form.set_metadata({'title':data.get('title','实验报告')})
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        text=''.join(''.join(k) for k in groups.values())
        for b in graphics:
            for field in ("rows","events","channels","columns","text"):
                text+=''.join(strings(b.get(field,[])))
        text+='IYUTZ13'
        counts={'latin':np.random.default_rng(seed+357),'_anchor' :seed+660,'_fonts':[]}
        for j in range(3):
            subset=''.join(ch for ch in set(text) if not ch.isascii() and (not j or ch.isalnum()))
            widths=build(subset,base/f'body{j}.ttf',j,personal=style.font=='我的字体')
            if j==0:em=widths
            name=font_id(subset,j,style.font=='我的字体')
            counts['_fonts'].append(name)
            pm.registerFont(TTFont(name,str(base/f'body{j}.ttf')))
        pm.registerFont(TTFont('Caveat',str(ASSETS/'English.ttf')))
        for ch in set(text):
            if ch.isascii() and not ch.isspace():
                em[ch]=pm.stringWidth(ch,'Caveat',1.018)
        if style.step!=1.:
            for ch in em:
                if not ch.isascii():
                    em[ch]*=style.step if ch.isalnum() else (1+style.step)*.5
        def label(c,t,x,y,size,center):
            t=compact_mixed_spaces(t)
            if center:x-=sum(em[ch]*size*(.93 if ch.isascii() and ch!=' ' else 1) for ch in t)/2
            c.saveState()
            c.translate(x,y-H)
            write(c,(t,size,0,'paragraph'),em,rng,counts,spacing,style,local=True)
            c.restoreState()
        figures=data.get('figures',{})
        if set(figures)-set(boxes):raise ValueError('检查插图栏目')
        c=canvas.Canvas(str(base/'ink.pdf'),pagesize=(595.32,841.92))
        for page in range(1,len(form)+1):
            page_w,page_h = form[page-1].rect.width,form[page-1].rect.height
            c.setPageSize((page_w,page_h))
            c.translate(0,page_h-H)
            for key,box in boxes.items():
                if page!=box[0] or (not groups[key] and key not in figures): continue
                if custom:
                    rect = regions[key]
                    if key in figures:
                        raise ValueError('自定义底版请将插图预先放入背景')
                    rows=layout(groups[key],em,box,spacing,style,width=max(1,rect.width-20))
                    for row in rows:
                        c.saveState()
                        c.translate(rect.x0+6+rng.uniform(-1,1),0)
                        write(c,row,em,rng,counts,spacing,style,local=True)
                        c.restoreState()
                    continue
                if key in figures:
                    fig=figures[key]
                    path=src.parent/fig['file']
                    if path.suffix.lower()=='.pdf':
                        with fitz.open(path) as document:
                            pg=document[fig['page']-1]
                            img=document.extract_image(pg.get_images()[fig.get('index',0)][0])['image']
                    else:
                        img=path.read_bytes()
                    pix=fitz.Pixmap(img)
                    top=fig['top']
                    width=fig['width']
                    height=width*pix.height/pix.width
                    if not (0<width<=466 and box[1]<=top and top+height<=box[2]):
                        raise ValueError('插图越界 '+key)
                    x=fig.get("x",max(69,(603-width)/2) if width>440 else 74)
                    if x<60 or x+width>544:raise ValueError("插图横向越界")
                    form[page-1].insert_image(fitz.Rect(x,top,x+width,top+height),stream=img)
                    cut=fig.get('after',0)
                    rows=[]
                    if cut:rows+=layout(groups[key][:cut],em,(page,box[1],top-6,*box[3:]),spacing,style)
                    if cut<len(groups[key]):rows+=layout(groups[key][cut:],em,(page,top+height+8,*box[2:]),spacing,style)
                    if not rows:continue
                else:
                    rows=layout(groups[key],em,box,spacing,style)
                print(key,len(rows),'lines',round(rows[0][1],1),'pt')
                for row in rows:write(c,row,em,rng,counts,spacing,style)
            for block in graphics:
                if block["page"]==page:
                    c.saveState()
                    artist.draw(c,block,label)
                    c.restoreState()
            c.showPage()
        c.save()
        with fitz.open(base/'ink.pdf') as ink:
            for i,p in enumerate(ink):
                if not p.get_contents():continue
                pix=p.get_pixmap(matrix=fitz.Matrix(3,3),colorspace=fitz.csGRAY)
                mask=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,-1)<245
                allowed=np.zeros_like(mask)
                for key,(n,t,b,*_) in boxes.items():
                    if i+1==n and (groups[key] or any(b["page"]==n for b in graphics)):
                        if custom:
                            rect=regions[key]
                            allowed[round(rect.y0*3):round(rect.y1*3),round(rect.x0*3):round(rect.x1*3)]=True
                        else:
                            allowed[round((t-3)*3):round((b+2)*3),60*3:544*3]=True
                if (mask & ~allowed).any():raise ValueError('第%d页字迹越界'%(i+1))
                if mask.any():overlay_with_ink_texture(form[i],p,dpi=400,seed=seed+105+i)
        out.parent.mkdir(parents=True,exist_ok=True)
        form.save(out,garbage=4,deflate=True)
        form.close()
    print(out.resolve())
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('input',type=Path)
    ap.add_argument('output',type=Path)
    ap.add_argument('--seed',type=int,default=597)
    args=ap.parse_args()
    render(args.input,args.output,args.seed)
