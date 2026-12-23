"""Reusable hand-drawn blocks, in PDF points from the top left."""
import numpy as np
from hand_draw_rl import (draw_hand_stroke, draw_hand_frac_bar, draw_hand_delta, draw_hand_sqrt,
    draw_hand_alnum, draw_hand_z_bar, draw_hand_table, draw_hand_plc_list,
    draw_hand_timing_diagram, compact_mixed_spaces, signed)

H=841.92
PEN=.96

def strings(obj):
    if isinstance(obj,str): yield obj
    elif isinstance(obj,(list,tuple)):
        for v in obj: yield from strings(v)

class Graphics:
    def __init__(self,seed):
        self.rng=np.random.default_rng(seed+200)

    def draw(self,c,b,label):
        kind=b["type"]
        x,y=b.get("x",72),H-b.get("top",0)
        size=b.get("size",14.1)
        def cell(c,t):label(c,t,0,-.30*size,size,True)
        if kind=="table":
            rows=b["rows"]
            heights=b.get("heights",[28]*len(rows))
            if len(heights)!=len(rows) or any(len(row)!=len(b["widths"]) for row in rows):
                raise ValueError("表格行列尺寸不匹配")
            draw_hand_table(c,x,y,b["widths"],heights,rows,cell,width=PEN,rng=self.rng)
        elif kind=="timing":
            draw_hand_timing_diagram(c,x,y,b["width"],b["events"],b["channels"],
                draw_label_fn=cell,rng=self.rng)
        elif kind=="plc":
            draw_hand_plc_list(c,x,y,b["col_width"],b["columns"],row_h=b.get("row_h",22),
                token_gap=10,pad_left=10,main_line_width=PEN,font_size=size,rng=self.rng)
        elif kind=="star_delta":
            if len(b["positions"])!=4:raise ValueError("需要四组公式坐标")
            self.formula(c,b["positions"])
        elif kind=="label":
            label(c,b["text"],x,y,size,b.get("center",False))
        else:raise ValueError("未知图形 "+kind)

    def char(self,c,x,y,ch,size=14.6):
        r=self.rng
        c.saveState()
        c.translate(x+r.uniform(-.16,.16),y+r.uniform(-.22,.22))
        size*=r.uniform(.97,1.03)
        if ch=='Δ':
            draw_hand_delta(c,-2.15,-2.3,size,width=PEN,is_subscript=True,rng=r)
        else:
            c.rotate(r.uniform(-1.6,1.6))
            w=c.stringWidth(ch,'Caveat',size*.93)
            draw_hand_alnum(c,compact_mixed_spaces(ch),-w*.5,-size*.28,font_size=size,rng=r)
            if ch=='Z':draw_hand_z_bar(c,-w*.5,-size*.28,w,size*.59,rng=r)
        c.restoreState()
    def sym(self,c,x,y,letter,sub):
        self.char(c,x,y,letter,14.8)
        self.char(c,x+7.6,y-3.7,sub,10.2)
    def eq(self,c,x,y):
        a=self.rng.uniform(-.38,.38)
        for d in (-1.65,1.65):
            draw_hand_stroke(c,(x-4.5,y+d-a),(x+4.5,y+d+a+self.rng.uniform(-.12,.12)),
                             width=.88,bow=.25,jitter=.10,overshoot=.28,rng=self.rng)
    def root(self,c,x,y,ch):
        draw_hand_sqrt(c,x-7.7,y-4.1,7.8,9.5,width=.90,rng=self.rng)
        self.char(c,x-2.1,y,'3',13.1)
        self.char(c,x+7.4,y,ch,14)
    def formula(self,c,positions):
        bar=lambda x,y,w:draw_hand_frac_bar(c,x-w*.5,y,w,width=.93,rng=self.rng)
        for i,(x,top) in enumerate(positions):
            c.saveState()
            c.translate(x+signed(self.rng,6,12),H-top+(3.5 if i<2 else 0)+signed(self.rng,1.5,2.5))
            c.rotate(signed(self.rng,.4,.8))
            if i<2:
                self.sym(c,0,0,'I','YΔ'[i])
                self.eq(c,21,0)
                bar(44,0,27)
                if i==0:
                    self.char(c,44,8.6,'U')
                    self.root(c,44,-11.8,'Z')
                else:
                    self.root(c,44,9.3,'U')
                    self.char(c,44,-9,'Z')
            else:
                v='IT'[i-2]
                self.sym(c,0,11,v,'Y')
                self.sym(c,0,-8.5,v,'Δ')
                bar(4,0,20)
                self.eq(c,25,0)
                self.char(c,44,8.7,'1',16.3)
                self.char(c,44,-8.8,'3',16.3)
                bar(44,0,14)
            c.restoreState()
