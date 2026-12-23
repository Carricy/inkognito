"""Extract prelab entries for a structured PDF manual."""
from pathlib import Path
import argparse,re,json
import pymupdf as fitz

def prepare(manual,number):
    with fitz.open(manual) as d:
        pages=[re.sub(r'^\s*\d+\s*\n','',p.get_text()).strip() for p in d]
        starts=[i for i,t in enumerate(pages) if re.match(r'^实验[一二三四五六七八九十]+[^\n]*\n\s*一、\s*实验目的',t)]
        if not 1<=number<=len(starts):
            raise ValueError('无法匹配实验序号，请手动核对章节')
        low,high=(starts+[len(d)])[number-1:number+1]
        sections=re.split(r'(?m)^\s*[一二三四五六七]、\s*实验(?:目的|内容|原理与方法|条件|步骤|注意事项|报告要求)[ \t]*\n','\n'.join(pages[low:high]))
        if len(sections)!=8:raise ValueError('请检查第%d次实验的章节标题'%number)
        data={'title':sections[0].strip()}
        for n,k in ((1,'purpose'),(3,'principle'),(4,'equipment'),(5,'steps'),(6,'notes')):
            chunks=re.split(r'\n(?=\s*\d+[.、]\s*)',sections[n].strip())
            data[k]=[re.sub(r' *\n *','',s).strip() for s in chunks if s.strip()]
        data.update(process=[],data=[],analysis=[],discussion=[])
        if number==1 and '：' in data['principle'][0] and d[low].get_images():
            before,after=data['principle'][0].split('：',1)
            if after:data['principle'][:1]=[before+'：',after]
            data['figures']={'principle':{'file':str(Path(manual).resolve()),'page':low+1,'index':0,'after':1,'top':392,'width':360}}
        print(data['title'],'PDF',low+1,'-',high)
        for i in range(low,high):
            print(i+1,[(j,g[2],g[3]) for j,g in enumerate(d[i].get_images())])
        print(sections[-1].strip())
        return data
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('manual',type=Path)
    ap.add_argument('number',type=int)
    ap.add_argument('destination',type=Path)
    a=ap.parse_args()
    obj=prepare(a.manual,a.number)
    with a.destination.open('x',encoding='utf-8') as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)
