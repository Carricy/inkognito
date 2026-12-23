"""Turn a pasted brief into the style and prelab draft for Codex."""
import sys,json,re,argparse
from pathlib import Path
from brief import parse,get_style,is_cad,ordinal,course
from prepare import prepare
ROOT=Path(__file__).resolve().parents[1]
MANUAL=ROOT/'assets'/'manual.pdf'

def lookup(path,name):
    import pymupdf as fitz
    target=course(name)
    exact=[];partial=[]
    with fitz.open(path) as pdf:
        for p in pdf:
            t=re.sub(r'^\s*\d+\s*\n','',p.get_text()).strip()
            m=re.match(r'^(实验[一二三四五六七八九十]+)([^\n]*)\n\s*一、\s*实验目的',t)
            if not m:continue
            if target in (course(m[2]),course(m[1]+m[2])):exact.append(ordinal(m[1]))
            elif target and target in course(m[2]):partial.append(ordinal(m[1]))
    hits=exact or partial
    if len(hits)!=1:raise ValueError("找不到唯一的实验名称，请核对实验序号或名称")
    return hits[0]
def draft(src,manual=None):
    request=parse(src.read_text('utf-8-sig'))
    course_name=request["课程名称"]
    style={k:request[k] for k in ('字体','字体粗细','字体大小','凌乱度','字间距')}
    want=request.get("指导书","").strip()
    if not manual and want and want not in ('默认','沿用','沿用原指导书','同上','沿用本课程指导书'):
        candidate=src.parent/want.strip('"')
        if not candidate.is_file(): raise ValueError("请使用 --manual 指定本次提供的指导书文件")
        manual=candidate
    auto=bool(manual)
    selected=manual or (MANUAL if auto else None)
    print("报告类型",request["报告类型"],"课程", course_name, "实验", request['实验'], "样式", style)
    for k in ('课堂记录','实验数据','补充要求'):
        if request.get(k):print(k,request[k])
    result={"title":course_name+" "+request['实验'],**{k:[] for k in
        ('purpose','principle','equipment','steps','notes','process','data','analysis','discussion')}}
    if auto and selected and selected.is_file():
        number=ordinal(request['实验'])
        if number is None:number=lookup(selected,request['实验'])
        if number<1:raise ValueError("实验序号必须为正整数")
        result=prepare(selected,number)
        # Remove the PDF's soft gaps next to Latin words, leaving English word spacing intact.
        for key in ('purpose','principle','equipment','steps','notes'):
            result[key]=[re.sub(r'(?<=[A-Za-z0-9]) +(?=[\u3400-\u9fff])','',s) for s in result[key]]
    else:
        print("按本次指导书核对并填入预习内容。当前仅准备了样式和栏目。",selected or "")
    result["report_type"]=request["报告类型"]
    if result["report_type"]=="综合":
        result.update(principle_more=[],steps_more=[],data_more=[],discussion_analysis=[],conclusion=[])
        fig=result.get("figures",{}).get("principle")
        if fig:
            fig["top"]=439
            # Preserve the manual's sequence after the first-page screenshot.
            result["principle_more"]=result["principle"][fig["after"]:]
            result["principle"]=result["principle"][:fig["after"]]
    result["style"]=get_style(style).to_dict()
    return result

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('request',type=Path)
    ap.add_argument('output',type=Path)
    ap.add_argument('--manual',type=Path)
    args=ap.parse_args()
    try:
        obj=draft(args.request,args.manual)
        with args.output.open('x',encoding='utf-8') as f:
            json.dump(obj,f,ensure_ascii=False,indent=2)
    except ValueError as e:
        sys.exit(str(e))
