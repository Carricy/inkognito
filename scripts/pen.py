"""Fit personal ink outlines to the regular line width of a gel pen."""
import json,cv2 as cv,numpy as np, math
from functools import lru_cache
import zlib
def font_id(chars,variant,personal):
    # ReportLab caches both registration keys and faces across documents.
    name='InkognitoLabNotes' if personal else 'InkognitoRegular'
    key=''.join(sorted(set(chars)|{' '})).encode('utf8')
    return f"{name}{variant}-{zlib.crc32(key):08X}"
from pathlib import Path
from PIL import ImageFont
from fontTools.ttLib import TTFont
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
ASSETS=Path(__file__).resolve().parents[1]/'assets'
private=ASSETS/'hand.json'
RAW=json.loads(private.read_text('utf-8')) if private.exists() else {}
# Avoid clipped, unclear and extreme-size variants.
for ch in '形原与实制零机线示状械比中可':
    RAW.pop(ch,None)
for ch,keep in {'的':[0,1],'能':[0,2],'用':[0,1],'作':[0,1,2],'向':[0,1],'到':[1],'变':[0,1],'使':[1],'出':[1],'调':[0],'相':[0],'开':[1]}.items():
    if ch in RAW: RAW[ch]=[RAW[ch][i] for i in keep if i<len(RAW[ch])]
N=192
REGULAR=ASSETS/'local.ttf'
if not REGULAR.exists():REGULAR=ASSETS/'ZhiMangXing-Regular.ttf'
GEL=ImageFont.truetype(str(REGULAR),round(N*.903))
CODES=set(TTFont(REGULAR).getBestCmap())
LUT=[]
KERNEL=np.array([[128,1,2],[64,0,4],[32,16,8]],np.float32)
for sub in (0,1):
    mask=[]
    for i in range(256):
        p=[bool(i & (1<<n)) for n in range(8)]
        transitions=sum(p[j] and not p[j-1] for j in range(8))
        a,b,c,d=p[::2]
        stop=(a and b and d or a and c and d) if sub else (a and b and c or b and c and d)
        mask.append(int(not(2<=sum(p)<=6 and transitions==1 and not stop)))
    LUT.append(np.uint8(mask))
def thin(a):
    for _ in range(44):
        before=cv.countNonZero(a)
        for table in LUT:
            index=cv.filter2D(a,cv.CV_8U,KERNEL)
            a=cv.bitwise_and(a,cv.LUT(index,table))
        if before==cv.countNonZero(a):break
    return a
def uniform(a,thickness):
    a=np.pad(a,15)
    a=(cv.GaussianBlur(a.astype(np.float32),(5,5),1.18)>.47).astype(np.uint8)
    spine=thin(a)
    # Smooth the pen centreline without shifting it at intersections.
    radius=N*thickness/2
    dt=lambda b:cv.distanceTransform(b,cv.DIST_L2,5)
    mono=radius-dt(1-spine)
    edge=dt(a)-dt(1-a)
    field=.82*mono+.18*np.clip(edge,-radius,radius)
    out=(cv.GaussianBlur(field,(9,9),1.65)>0).astype(np.uint8)
    return out
@lru_cache(4000)
def base(ch,idx=0,personal=True):
    if ch.isspace():return [],233
    personal=personal and ch in RAW
    if personal:
        paths=[np.array(p,float) for p in RAW[ch][idx]]
        pts=np.vstack(paths)
        wh=np.ptp(pts,axis=0)
        size=np.clip(wh*.0146,[.615,.67],[.876,.94])
        if ch in '中可了手力下':size[0]=max(.37,wh[0]*.0138)
        if ch in '件式':size[0]=max(.76,size[0])
        if ch in '的面和动':size[1]=max(.725,size[1])
        shift=pts.min(0)
        a=np.zeros((N+8,N+8),np.uint8)
        cv.fillPoly(a,[np.rint((p-shift)/wh*size*N+4).astype('int32') for p in paths],1)
    else:
        if ord(ch) not in CODES:
            raise ValueError('缺少字形 '+ch+'，请改用文字或替换为涵盖该字形的本地字体')
        mask=GEL.getmask(ch,mode='L')
        a=(np.asarray(mask).reshape(mask.size[::-1])>119).astype('uint8')
    ismark=ch in '，。；：、“”！？（）《》'
    if ismark:a=np.pad(a,8)
    else:a=uniform(a,.057 if personal else .056)
    curves,_=cv.findContours(a,cv.RETR_TREE,cv.CHAIN_APPROX_SIMPLE)
    cc=[cv.approxPolyDP(c,.79,True)[:,0,:].astype(float) for c in curves if cv.contourArea(c)>7]
    if not cc:raise ValueError('无笔画 '+ch)
    pts=np.vstack(cc)
    center=(pts.min(0)+pts.max(0))*.5
    adv=1000
    cy=351
    if ismark:
        adv=440 if ch not in '“”（）《》' else 550
        cy=85 if ch in '，。、' else 597 if ch in '“”' else 260 if ch in '；：' else 350
    result=[]
    for p in cc:
        x,y=((p-center)*1000/N).T
        result.append(np.stack((x+adv/2,cy-y),axis=1))
    return result,adv
def make(ch,variant=0,personal=True):
    idx=variant%len(RAW[ch]) if personal and ch in RAW else 0
    paths,adv=base(ch,idx,personal)
    if not variant:return paths,adv
    result=[]
    phase=ord(ch)*.41+variant*2.1
    for p in paths:
        x,y=p.T
        dx=14*np.sin(y/206+phase)+6*np.sin(x/188-phase)
        dy=13*np.cos(x/219-phase)+7*np.sin(y/161+phase)
        result.append(np.stack((x+dx,y+dy),axis=1))
    return result,adv
def build(chars,file,variant=0,personal=True):
    builder=FontBuilder(1000,isTTF=True)
    chars=sorted(set(chars)|{' '})
    codes={ord(c):'u%04X'%ord(c) for c in chars}
    outlines={'.notdef':TTGlyphPen(None).glyph()}
    metrics={'.notdef':(500,0)}
    widths={}
    for ch in chars:
        name=codes[ord(ch)]
        paths,adv=make(ch,variant,personal)
        pen=TTGlyphPen(None)
        for path in paths:
            start=(path[0]+path[-1])*.5
            pen.moveTo(tuple(start))
            for i,v in enumerate(path):
                end=(path[(i+1)%len(path)]+v)*.5
                pen.qCurveTo(tuple(v),tuple(end))
            pen.closePath()
        outlines[name]=pen.glyph()
        metrics[name]=(adv,round(min((p[:,0].min() for p in paths),default=0)))
        widths[ch]=adv/1000
    builder.setupGlyphOrder(list(outlines))
    builder.setupCharacterMap(codes)
    builder.setupGlyf(outlines)
    builder.setupHorizontalMetrics(metrics)
    builder.setupHorizontalHeader(ascent=930,descent=-220)
    builder.setupNameTable(dict(familyName='Inkognito Lab Notes',styleName='Regular',
        fullName='Inkognito Lab Notes',psName=font_id(chars,variant,personal),uniqueFontIdentifier=font_id(chars,variant,personal)))
    builder.setupOS2(sTypoAscender=930,sTypoDescender=-220,usWinAscent=970,usWinDescent=250,fsType=0)
    builder.setupPost()
    builder.setupMaxp()
    builder.save(str(file))
    return widths
