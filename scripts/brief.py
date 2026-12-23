"""Chinese report brief. Keep input instructions, style and report text separate."""
from dataclasses import dataclass
from pathlib import Path
import re,unicodedata

KEYS={
    "报告类型":"报告类型","实验报告类型":"报告类型","类型":"报告类型",
    "课程名称":"课程名称","课程":"课程名称","实验":"实验","实验名称":"实验","实验序号":"实验",
    "字体":"字体","字体用":"字体","手写字体":"字体","凌乱度":"凌乱度","字间距":"字间距","字距":"字间距",
    "字体大小":"字体大小","字号":"字体大小","字大小":"字体大小",
    "字体粗细":"字体粗细","笔画粗细":"字体粗细","粗细":"字体粗细","笔迹粗细":"字体粗细",
    "指导书":"指导书","实验指导书":"指导书","课堂记录":"课堂记录","实验记录":"课堂记录",
    "实验数据":"实验数据","原始数据":"实验数据","数据":"实验数据","补充要求":"补充要求","备注":"补充要求"
}
NAMES={"我的字体":"我的字体","我的手写体":"我的字体","我的":"我的字体","个人手写体":"我的字体",
       "默认":"默认","钟齐志莽行书":"默认"}
PITCH_NAMES={"大":10,"中":8,"小":7,"超小":6}
PITCH=(0,.755,.78,.805,.835,.866,.90,.935,.97,1.03,1.105)
SIZE=(0,.88,.92,.96,1.,1.04,1.08,1.12,1.16,1.20,1.24)
# Signed total stroke change in em. Old printed reference = 4.
INK=(0,-.013,-.0085,-.004,0,.0058,.0096,.0134,.0172,.021,.0248)
# 3 is deliberately the unchanged natural-spacing reference.
FACTOR=(0,.22,.61,1.,1.65,2.30,2.48,2.72,2.96,3.22,3.5)
ORDINALS="一 二 三 四 五 六 七 八 九 十 十一 十二 十三 十四 十五 十六 十七 十八 十九 二十".split()
def clean(s):
    return unicodedata.normalize("NFKC",str(s)).strip().rstrip("。;；").strip()
def course(s):
    return re.sub(r"[\s、/\\_-]+","",clean(s)).casefold()
def is_cad(s):
    return course(s) in {"cad","sw","solidworks","机械cad","机械cadcae","机械cadcaecam","cadcaecam","cadcae"}
def ordinal(s):
    t=re.sub(r"\s+","",clean(s))
    m=re.fullmatch(r"(?:实验)?第?([0-9一二三四五六七八九十两]+)个?(?:实验)?",t)
    if not m:return None
    tok=m[1].replace('两','二')
    if tok.isdecimal():return int(tok)
    if tok in ORDINALS:return ORDINALS.index(tok)+1
    return None

@dataclass(frozen=True)
class Style:
    font:str="默认"
    level:int=3
    pitch:int=8
    weight:int=5
    size:int=4
    @property
    def scale(self):return SIZE[self.size]
    @property
    def ink(self):return INK[self.weight]
    @property
    def amplitude(self):return FACTOR[self.level]
    @property
    def step(self):return PITCH[self.pitch]
    def to_dict(self):
        return {"字体":self.font,"字体粗细":self.weight,"字体大小":self.size,"凌乱度":self.level,"字间距":self.pitch}

def get_style(src):
    if not isinstance(src,dict):raise ValueError("样式必须是字段表")
    unknown=set(src)-{"字体","字体粗细","字体大小","凌乱度","字间距"}
    if unknown:raise ValueError("未识别样式字段 "+'、'.join(sorted(unknown)))
    f=clean(src.get("字体","")) or "默认"
    level=clean(src.get("凌乱度","")) or "3"
    weight=clean(src.get("字体粗细","")) or "5"
    p=clean(src.get("字间距","")) or "8"
    p=str(PITCH_NAMES.get(p,p))
    size=clean(src.get("字体大小","")) or "4"
    if f not in NAMES:raise ValueError("字体请填“我的字体”或“默认”")
    if not re.fullmatch(r"(?:[1-9]|10)",level):raise ValueError("凌乱度请填 1 到 10 的整数")
    if not re.fullmatch(r"(?:[1-9]|10)",weight):raise ValueError("字体粗细请填 1 到 10 的整数")
    for k,v in (("字间距",p),("字体大小",size)):
        if not re.fullmatch(r"(?:[1-9]|10)",v):raise ValueError(k+"请填 1 到 10 的整数")
    return Style(NAMES[f],int(level),int(p),int(weight),int(size))

def report_type(value):
    v=clean(value) or "普通"
    if v in ("普通","普通的","普通型","普通实验","普通报告","普通实验报告"):return "普通"
    if v in ("综合","综合的","综合性","综合型","综合实验","综合性实验","综合报告","综合性实验报告","综合实验报告"):return "综合"
    raise ValueError("报告类型请填普通或综合")

def parse(text):
    # Only split delimiters that actually introduce another form field.
    keys="|".join(sorted(KEYS,key=len,reverse=True))
    text="\n".join(line for line in text.lstrip("\ufeff").splitlines()
                   if not line.lstrip().startswith(("#","＃")))
    field=re.compile(r"(?:^|[；;，,。\n])[\t 　]*(?:[-*]\s*)?("+keys+r")\s*(?:[（(][^）)\n]*[）)])?\s*[:：]",re.M)
    hits=list(field.finditer(text))
    result={}
    for i,m in enumerate(hits):
        k=KEYS[m[1]]
        v=text[m.end():hits[i+1].start() if i+1<len(hits) else None].strip().rstrip("；;")
        if k in result and result[k] and result[k]!=v:raise ValueError("重复填写 "+k)
        result[k]=v
    for k in ("课程名称","实验"):
        if not result.get(k):raise ValueError("请填写"+k)
    result["报告类型"]=report_type(result.get("报告类型",""))
    style=get_style({k:result[k] for k in ("字体","字体粗细","字体大小","凌乱度","字间距") if k in result})
    result.update(style.to_dict())
    return result
