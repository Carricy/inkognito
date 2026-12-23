"""Read local backgrounds and propose editable writing regions in PDF points."""
import io
from pathlib import Path

import cv2
import numpy as np
import pymupdf as fitz
from PIL import Image, ImageOps


def load_background(path):
    path = Path(path)
    if path.suffix.lower() == '.pdf':
        doc = fitz.open(path)
        if doc.needs_pass:
            raise ValueError('请先解锁 PDF')
        for page in doc:
            if page.rotation:
                page.remove_rotation()
        return doc
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image).convert('RGBA')
        white = Image.new('RGB', image.size, 'white')
        white.paste(image, mask=image.getchannel('A'))
        data = io.BytesIO()
        white.save(data, format='PNG')
        scale = 595.32 / min(image.size)
        doc = fitz.open()
        page = doc.new_page(width=image.width*scale, height=image.height*scale)
        page.insert_image(page.rect, stream=data.getvalue())
        return doc


def suggest(page):
    """Find blank bands between printed rows. Ignore isolated rules and speckles."""
    w, h = page.rect.width, page.rect.height
    pix = page.get_pixmap(colorspace=fitz.csGRAY)
    a = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width)
    ink = (a < 190).astype(np.uint8)
    for size in [(max(30, int(w*.15)), 1), (1, max(30, int(h*.10)))]:
        lines = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones(size[::-1], np.uint8))
        ink[lines != 0] = 0
    occupied = ink[:,int(w*.04):int(w*.96)].sum(axis=1) > max(3, w*.01)
    boundaries = np.flatnonzero(np.diff(np.r_[True, occupied, True])).reshape(-1, 2)
    words = page.get_text('blocks')
    regions = []
    for a, b in boundaries:
        top, bottom = max(a+10,h*.045), min(b-15,h*.95)
        if bottom-top < 32:
            continue
        nearby = [line for line in words if line[6]==0 and abs(line[3]-a)<12]
        name = max(nearby, key=lambda line:line[3])[4].strip().split('\n')[-1][:26] if nearby else ''
        regions.append(dict(name=name or f'区域 {len(regions)+1}',page=page.number+1,
                            rect=[round(w*.11,1),round(float(top),1),round(w*.89,1),round(float(bottom),1)]))
    return regions


def plain_form(boxes):
    doc = fitz.open()
    names = '实验目的 实验原理 仪器与材料 实验步骤 注意事项 实验过程 原始数据 结果分析 讨论与改进'.split()
    headings = dict(zip('purpose principle equipment steps notes process data analysis discussion'.split(),names))
    headings.update(principle_more='原理续页',steps_more='步骤续页',data_more='数据续页',
                    discussion_analysis='分析与讨论',conclusion='结论')
    for n in range(1,1+max(v[0] for v in boxes.values())):
        p = doc.new_page(width=595.32,height=841.92)
        color = (.12,.28,.32)
        p.insert_text((65,34),'INKOGNITO    /    LAB NOTES',fontsize=10,fontname='hebo',color=color)
        p.insert_text((504,34),f'{n:02d}',fontsize=11,color=color)
        p.draw_line((65,45),(530,45),width=.8,color=color)
        if n == 1:
            p.insert_text((65,104),'实验报告',fontname='china-s',fontsize=25,color=color)
            for i,t in enumerate(['项目','记录人','日期']):
                y=144+i*28
                p.insert_text((65,y),t,fontname='china-s',fontsize=12,color=color)
                p.draw_line((118,y+2),(529,y+2),width=.4,color=color)
        for key,(page,top,*_) in boxes.items():
            if n == page:
                p.insert_text((65,top-11),headings[key],fontname='china-s',fontsize=14,color=color)
    return doc
