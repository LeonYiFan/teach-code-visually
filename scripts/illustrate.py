"""Render quantitative teaching diagrams with the same local fonts in chat and in print."""
import argparse
import json
import math
from pathlib import Path
import random
import re
try:
    import pymupdf as pdf
except ImportError:
    import fitz as pdf

W = 1200
NAVY, BODY, MUTED, RULE = "112f48", "29475c", "466277", "cbdce5"
TEAL, RED, BLUE, GOLD = "00786f", "bd2e49", "215d9a", "9e581a"
PAPER, WHITE, GREY = "fffefd", "ffffff", "f0f5f8"
MINT, PINK, SKY, SAND = "e1f3ee", "fce7ed", "e5f0fc", "fdf0de"
PALETTE = [(BLUE, SKY), ("84458e","f3e8f7"), ("9c530e","ffeed7"), ("156c56","e2f4ed")]
FONTS = [pdf.Font("helv"), pdf.Font("hebo")]


def rgb(s):
    return tuple(b/255 for b in bytes.fromhex(s)) if s else None


def need(condition, why):
    if not condition:
        raise ValueError(why)


def num(x):
    need(math.isfinite(x), "不能绘制非有限数值。")
    return f"{x:.8g}" if abs(x) < .001 else f"{x:.3f}".rstrip("0").rstrip(".")


def unique_items(pairs):
    data = {}
    for k, v in pairs:
        need(k not in data, f"图中含有重复的名称或键，请先核对。{k}")
        data[k] = v
    return data


class Board:
    def __init__(self, doc, h, spec):
        self.page = doc.new_page(width=W, height=h)
        self.height = h
        self.labels = []
        self.box(0, 0, W, h, PAPER)
        self.text(46, 74, spec["title"], 44, NAVY, 1, 0, 880)
        self.box(951, 31, 203, 54, MINT, 12)
        self.text(1052, 67, spec["tag"], 24, TEAL, 1, .5, 185)
        self.text(47, 125, spec["guide"], 26, MUTED, limit=1104)
        self.line(46, 154, 1154, 154, RULE, 1.7)

    def box(self, x, y, w, h, fill=None, r=0, edge=None, lw=2):
        a = dict(fill=rgb(fill), color=rgb(edge), width=lw if edge else 0)
        if r:
            a["radius"] = min(.49, r/min(w,h))
        try:
            self.page.draw_rect((x,y,x+w,y+h), **a)
        except TypeError:
            a.pop("radius", None)
            self.page.draw_rect((x,y,x+w,y+h), **a)

    def dot(self, x, y, r, fill=None, edge=None, lw=2, dash=None):
        self.page.draw_circle((x,y), r, color=rgb(edge), fill=rgb(fill),
                              width=lw if edge else 0, dashes=dash)

    def line(self, x, y, u, v, color=RULE, width=2, dash=None):
        self.page.draw_line((x,y), (u,v), color=rgb(color), width=width, lineCap=1, dashes=dash)

    def arrow(self, x, y, u, color=TEAL):
        self.line(x,y,u,y,color,3.5)
        for sign in (-1,1):
            self.line(u-12,y+sign*9,u,y,color,3.5)

    def text(self,x,y,s,size=26,col=NAVY,b=0,align=0,limit=1000):
        s = str(s)
        need(s.strip() and "\n" not in s, "标签应为非空的单行文本。")
        font = FONTS[b] if s.isascii() else FONTS[0]
        size = min(size, limit/font.text_length(s, fontsize=1))
        width = font.text_length(s, fontsize=size)
        left = x-width*align
        need(size >= 21 and left >= 0 and left+width <= W and y-size>=0 and y+size*.25<=self.height,
             "文字超出可读范围，请缩短或拆图。"+s)
        bounds = pdf.Rect(left,y-size*.83,left+width,y+size*.16)
        for old, label in self.labels:
            need((old & bounds).get_area()<4, f"文字相撞，请缩短或调整位置。{label} / {s}")
        self.labels.append((bounds, s))
        tw = pdf.TextWriter(self.page.rect)
        tw.append((left,y),s,font=font,fontsize=size)
        tw.write_text(self.page,color=rgb(col),render_mode=2 if b and not s.isascii() else 0)

    def summary(self, msg):
        self.box(46,self.height-113,1108,80,MINT,13)
        self.text(600,self.height-62,msg,30,TEAL,1,.5,1064)

    def badge(self, x, y, label, col, r=24):
        self.dot(x,y,r,WHITE,col,2)
        self.dot(x,y,r-4,col)
        self.text(x,y+8.8,label,24,WHITE,1,.5,r*1.46)


def counts(s):
    keys, rows = list(s["counts"]), s["features"]
    need(2<=len(keys)<=4 and 1<=len(rows)<=4 and len(set(rows))==len(rows),
         "请选 2–4 个对象、1–4 个不重复特征。")
    values = s["counts"]
    need(all(len(v)==len(rows) and all(type(x) is int and x>=0 for x in v) for v in values.values()),
         "每列需要与特征等长的非负整数。")
    need(s["focus"] in keys, "指定的高亮列不存在。")
    return keys, rows, values


def wave(c,x,y,col,scale=1):
    path = c.page.new_shape()
    for i in range(3):
        a = x+21*i*scale
        path.draw_bezier((a,y),(a+5*scale,y-16),(a+16*scale,y+16),(a+21*scale,y))
    path.finish(color=rgb(col),width=5.1,closePath=False,lineCap=1)
    path.commit()
    c.dot(x-4,y,5.7,WHITE,col,3)
    c.dot(x+66*scale,y,5,col)


def composition(doc,s):
    keys, rows, values = counts(s)
    pick = s["compare"]
    need(len(pick)==len(set(pick))==2 and s["focus"] in pick and all(a in keys for a in pick),
         "compare 请选两个名称不同的对象，其中一个是 focus。")
    wide = any(FONTS[1].text_length(name, fontsize=23) > 61 for name in rows)
    c = Board(doc,704,s)
    for j,key in enumerate(pick):
        x = 46+564*j
        tone,wash = (RED,PINK) if key==s["focus"] else (TEAL,MINT)
        col = values[key]
        need(0<=sum(col)<=5, "一幅点内示意最多画 5 个计数。较大数字请用矩阵表示。")
        c.box(x,182,544,380,WHITE,18,RULE,1.8)
        c.box(x+17,199,510,267,"f9fbfc",15)
        cx,cy = x+160,333
        c.dot(cx,cy,116,wash)
        c.dot(cx,cy,108,"ffffff",tone,2.5,"[6 6] 0")
        c.badge(x+52,230,key,tone,27)
        parts = [i for i,n in enumerate(col) for _ in range(n)]
        for k,ix in enumerate(parts):
            yy = cy+(k-(len(parts)-1)/2)*min(52,120/max(1,len(parts)-1))
            color, tint = PALETTE[ix]
            wave(c,cx-(67 if wide else 58),yy,color,.82 if wide else 1)
            c.text(cx+(41 if wide else 46),yy+8,rows[ix],23,color,1,.5,90 if wide else 61)
        if not parts:
            c.text(cx,cy+8,"0",35,MUTED,1,.5)
        c.line(x+307,232,x+307,433)
        for i,(name,v) in enumerate(zip(rows,col)):
            yy=cy+(i-(len(rows)-1)/2)*min(71,160/max(1,len(rows)-1))
            fg,bg=PALETTE[i]
            c.box(x+(317 if wide else 330),yy-22,109 if wide else 84,44,bg if v else GREY,9)
            c.text(x+372,yy+9,name,25,fg if v else MUTED,1,.5,101 if wide else 78)
            c.text(x+(474 if wide else 459),yy+10,"× "+str(v),27,NAVY if v else MUTED,1,.5,75)
        c.text(x+133,526,f"{sum(col)} 个 {s.get('unit','UMI')}",32,NAVY,1,.5,232)
        c.line(x+259,493,x+259,539)
        c.text(x+397,526,f"{sum(v>0 for v in col)} 种{s.get('kind','基因')}",32,tone,1,.5,232)
    c.summary(s["takeaway"])


def matrix(doc,s):
    keys,rows,values=counts(s)
    need(len(s["labels"])==2, "需要两个对照标题。")
    c=Board(doc,507+64*len(rows),s)
    k=s["focus"]
    op=s.get("operation","positive")
    need(op in ("positive","keep"), "operation 只能是 positive 或 keep。")
    if op=="keep":
        keep=s["keep"]
        need(keep and len(keep)==len(set(keep)) and set(keep)<=set(keys), "保留列有重复、为空或不存在。")
        after={a:values[a] for a in keep}
    else:
        after={a:[int(v>0) for v in values[a]] for a in keys}
    def theme(a):
        if a==k:
            return RED,PINK
        if a not in after:
            return GOLD,SAND
        return TEAL,MINT
    for j,(title,data) in enumerate(zip(s["labels"],(values,after))):
        x=46+638*j
        c.text(x+235,207,title,29,NAVY,1,.5,466)
        maxval=max(1,max(max(v) for v in values.values()))
        lead=134
        cw=(470-lead)/len(data)
        for r,name in enumerate([s.get("row_label","基因")]+rows+["合计"]):
            y=233+r*64
            c.box(x,y,lead-4,60,GREY,6)
            c.text(x+(lead-4)/2,y+39,name,25,NAVY,1,.5,lead-12)
            for z,(a,col) in enumerate(data.items()):
                u=x+lead+z*cw
                fill,fg=GREY,NAVY
                if r in (0,len(rows)+1):
                    v=a if not r else sum(col)
                    fg,fill=theme(a)
                else:
                    v=col[r-1]
                    if v==0:
                        fg,fill=MUTED,"f1f5f8"
                    elif v/maxval>.65:
                        fg,fill=WHITE,"286394"
                    else:
                        fg,fill=BLUE,"d9eafa"
                c.box(u,y,cw-4,60,fill,6)
                c.text(u+(cw-4)/2,y+40,v,27,fg,int(r in (0,len(rows)+1) or v!=0),.5,cw-13)
        if k in data:
            c.box(x+lead+list(data).index(k)*cw-1,232,cw-2,64*(len(rows)+2)-2,None,7,RED,2.3)
    c.text(600,252+32*len(rows),s.get("action","> 0" if op=="positive" else "选列"),28,TEAL,1,.5,142)
    c.arrow(550,289+32*len(rows),650)
    if op=="positive":
        note=f"{k}     "+ " + ".join(map(str,values[k]))+f" = {sum(values[k])}     →     "+" + ".join(map(str,after[k]))+f" = {sum(after[k])}"
    else:
        note=s.get("takeaway",f"{len(keys)} 列变成 {len(after)} 列，保留列的计数不变。")
    c.summary(note)


def tissue(c, x, y, w, h):
    """Synthetic decorative histology only. No tissue calls or measurements."""
    rand = random.Random(818)
    cx,cy=x+w*.50,y+h*.505
    def at(a,r):
        f=r*(.9 + .055*math.cos(3*a+.3) + .06*math.sin(5*a-.4)+.018*math.cos(13*a))
        return cx+f*w*.485*math.cos(a),cy+f*h*.482*math.sin(a)
    c.page.draw_polyline([at(i*math.pi/110,1) for i in range(220)],
                         color=rgb("db9ab6"),fill=rgb("f8d5df"),width=1.5,closePath=True)
    path=c.page.new_shape()
    def speck(u,v,r,fill,edge=None,lw=0):
        path.draw_circle((u,v),r)
        path.finish(color=rgb(edge),fill=rgb(fill),width=lw)
    for _ in range(240):
        u,v=at(rand.random()*math.tau,.91*math.sqrt(rand.random()))
        speck(u,v,rand.uniform(4,13),rand.choice(["f1bace","fce4e6","eeb6cc","f2c8d9"]))
    for ax,ay,rr in [(.29,.37,.113),(.62,.25,.106),(.46,.72,.094),(.72,.62,.115)]:
        u,v=x+ax*w,y+ay*h
        radius=h*rr
        speck(u,v,radius,"dfb0d2","c482ac",1.6)
        speck(u,v,radius*.70,"f9dce8")
        for m in range(46):
            t=m*math.tau/46
            z=rand.uniform(.73,.95)*radius
            speck(u+math.cos(t)*z,v+math.sin(t)*z,rand.uniform(1.2,2.6),"a5699c")
    for _ in range(770):
        u,v=at(rand.random()*math.tau,.977*math.sqrt(rand.random()))
        speck(u,v,rand.uniform(1.2,3.3),rand.choice(["a3668d","c981a7","996093","c2759a","cf99b8"]))
    path.commit()


def positions(doc,s):
    w,h=s["image_size"]
    z=s["scale"]
    points=s["points"]
    k=s["focus"]
    need(w>0 and h>0 and .95<=w/h<=1.85 and 0<z<=1 and 1<=len(points)<=6 and k in points,
         "坐标示意图需要宽高比 0.95–1.85 的画布、1–6 个点和 0 到 1 的正缩放系数。")
    for a,(u,v) in points.items():
        need(.075<=u/w<=.925 and .075<=v/h<=.925, "点靠近边缘，请改用带留白的坐标布局。")
        for b,(i,j) in points.items():
            need(a==b or math.hypot(i-u,j-v)*min(480/w,382/h)>=54,"两个点的标签将重叠，请放大局部。")
    ref=s.get("reference")
    if ref:
        need(ref in points and ref!=k and "um_per_px" in s, "距离演示需提供另一个点和原图标定值。")
    c=Board(doc,868 if ref else 808,s)
    ww=min(480,382*w/h)
    hh=ww*h/w
    for j,f in enumerate((1,z)):
        mid=290+620*j
        x=mid-ww/2
        y=431-hh/2
        title=("原图坐标" if not j else "缩小后的 HE 示意图") + f"    {num(f*w)} × {num(f*h)} px"
        c.text(mid,210,title,27,NAVY,1,.5,508)
        c.box(x,y,ww,hh,"fff6f8" if j else GREY,10,"e5c4ce" if j else RULE,1.8)
        if j:
            tissue(c,x,y,ww,hh)
        else:
            for m in range(1,8):
                c.line(x+ww*m/8,y+2,x+ww*m/8,y+hh-2,RULE,1.3)
            for m in range(1,6):
                c.line(x+2,y+hh*m/6,x+ww-2,y+hh*m/6,RULE,1.3)
        a,b=points[k]
        xx=x+a/w*ww
        yy=y+b/h*hh
        c.line(x,yy,xx,yy,RED,2.2,"[7 6] 0")
        c.line(xx,y,xx,yy,RED,2.2,"[7 6] 0")
        # Keep optional axis labels away from points. The full pair is always printed below.
        for axis,number,xc,yc in [("X",a*f,xx,y+24),("Y",b*f,x+62,yy)]:
            label = f"{axis}  {num(number)}"
            width = 22*FONTS[1].text_length(label,fontsize=1)+20
            if (width>120 or xc-width/2<x or xc+width/2>x+ww or
                any(abs(x+u/w*ww-xc)<width/2+29 and abs(y+v/h*hh-yc)<47 for u,v in points.values())
                or (axis=="Y" and (xx<x+width+35 or yy<y+72))):
                continue
            c.box(xc-width/2,yc-17,width,34,WHITE,6)
            c.text(xc,yc+8,label,22,RED,1,.5,width-8)
        for key,(u,v) in points.items():
            c.badge(x+u/w*ww,y+v/h*hh,key,RED if key==k else TEAL,24)
        c.text(mid,671,f"{k} = ({num(a*f)}, {num(b*f)}) px",30,NAVY,1,.5,495)
    c.text(600,402,"× "+num(z),27,TEAL,1,.5,118)
    c.arrow(555,431,645)
    if "um_per_px" in s:
        u=s["um_per_px"]
        need(0<u and math.isfinite(u),"必须给出正数标定比例。")
        if ref:
            delta=math.hypot(points[ref][0]-a,points[ref][1]-b)
            c.box(46,699,1108,136,MINT,13)
            c.text(600,749,f"{k} 与 {ref} 相距 {num(delta)} 个原图像素，换算后相距 {num(delta*u)} µm",27,TEAL,1,.5,1064)
            c.text(600,804,f"{k} 的物理坐标    ({num(a)}, {num(b)}) × {num(u)} = ({num(a*u)}, {num(b*u)}) µm",31,NAVY,1,.5,1064)
        else:
            c.summary(f"原图每像素 {num(u)} µm，{k} 的物理坐标为 ({num(a*u)}, {num(b*u)}) µm")
    else:
        c.summary("两幅图等宽展示。坐标数值发生改变，点的相对位置保持不变。")


def registered(doc, s, base):
    """Show the same supplied 8-bit RGB/gray PNG twice. Draw only on the right."""
    path = Path(base) / s["image"]
    from build_lesson import check_source_png
    w,h = check_source_png(path)
    pix = pdf.Pixmap(str(path))
    need(not pix.alpha and (pix.width, pix.height)==(w,h), "请使用无透明通道的原图。")
    need(s["image_size"]==[w,h], "声明的显示图宽、高与 PNG 不一致，请核对层级与方向。")
    z, pts, key = s["scale"], s["points"], s["focus"]
    need(isinstance(z,(float,int)) and not isinstance(z,bool) and 0 < z <= 1,
         "scale 是原生像素到所选底图像素的正比例，已在显示层时填 1。")
    need(isinstance(pts,dict) and 1<=len(pts)<=2 and key in pts, "请指定一个目标点和至多一个对照点。")
    size = min(506/w, 460/h)
    dw, dh = size*w, size*h
    need(min(dw,dh)>=145, "底图过于狭长，请为它单独排版。")
    c = Board(doc, 874, s)
    top = 463-dh/2
    for i, title in enumerate(("原色底图", "同一底图 + 定位标记")):
        x = (319 if not i else 881)-dw/2
        c.text(x+dw/2,204,title,29,NAVY,1,.5,510)
        c.page.insert_image((x,top,x+dw,top+dh), pixmap=pix)
    seen = []
    for ix, (name, (a,b)) in enumerate(pts.items()):
        need(all(isinstance(t,(int,float)) and not isinstance(t,bool) and math.isfinite(t) for t in (a,b)),
             "坐标必须是有限数值。")
        u, v = a*z, b*z
        need(0<=u<w and 0<=v<h, "标记越过底图范围，请核对轴序、原点和缩放。")
        px, py = x+u*size, top+v*size
        need(all(math.hypot(px-i,py-j)>=32 for i,j in seen), "标记太近，请分图或使用局部放大。")
        seen.append((px,py))
        col = RED if name==key else TEAL
        c.dot(px,py,12,None,WHITE,8)
        c.dot(px,py,12,None,col,4)
        c.dot(px,py,2.8,col,WHITE,1)
        cx = 600 if len(pts)==1 else 322+ix*556
        c.text(cx,747,f"{name} = ({num(u)}, {num(v)}) px",27,col,1,.5,505)
    c.summary(f"{w} × {h} px    /    (x, y) × {z:.10g}    /    左上角为原点，向右、向下为正")


def match(doc,s):
    left,right=s["left"],s["right"]
    focus=s["focus"]
    need(2<=len(left)<=5 and set(left)==set(right) and focus in left, "只支持两组相同且唯一的键。")
    need(len(s["labels"])==2, "需要两个对照标题。")
    c=Board(doc,358+len(left)*84,s)
    for j,side in enumerate([left,right]):
        x=46+j*712
        c.text(x+198,207,s["labels"][j],28,NAVY,1,.5,380)
        for i,(key,val) in enumerate(side.items()):
            yc=265+84*i
            fg,bg=(RED,PINK) if key==focus else (TEAL,MINT)
            c.box(x,yc-32,396,64,bg if key==focus else GREY,9)
            c.box(x+10,yc-24,118,48,fg,7)
            c.text(x+69,yc+9,key,26,WHITE,1,.5,105)
            c.text(x+260,yc+9,val,25,fg if key==focus else NAVY,1,.5,245)
    for key in sorted(left,key=lambda a:a==focus):
        y,z=265+84*list(left).index(key),265+84*list(right).index(key)
        path=c.page.new_shape()
        path.draw_bezier((457,y),(587,y),(613,z),(741,z))
        hi=key==focus
        path.finish(width=6 if hi else 3.5,color=rgb(RED if hi else "80b3ad"),closePath=False)
        path.commit()
        for x,v in [(457,y),(741,z)]:
            c.dot(x,v,6,RED if hi else TEAL)
    c.summary(s["takeaway"])


DRAW = {"composition":composition,"matrix":matrix,"positions":positions,"match":match}


def render(specs, dest, *, booklet=False, base=Path(".")):
    dest=Path(dest)
    need(isinstance(specs, list) and all(isinstance(s, dict) for s in specs), "图形参数应为 JSON 对象列表。")
    names=[s["name"] for s in specs]
    need(names and all(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,60}",name) for name in names)
         and len({n.lower() for n in names})==len(names), "请输入唯一的短文件名。")
    targets=[dest/(n+".png") for n in names]
    if booklet:
        targets.append(dest/"diagrams.pdf")
    need(not any(p.exists() for p in targets),"同名图已存在，请使用另一版本名或新的输出路径。")
    with pdf.open() as doc:
        for s in specs:
            need((s.get("type") in DRAW or s.get("type")=="registered") and s.get("tag"), "请指定图的类型和数据来源。")
            need(s["type"]!="positions" or "模拟" in s["tag"] or "示意" in s["tag"],
                 "内置组织底图只能标为模拟或示意。")
            if s["type"]=="registered":
                registered(doc,s,base)
            else:
                DRAW[s["type"]](doc,s)
        dest.mkdir(parents=True,exist_ok=True)
        for p,name in zip(doc,names):
            p.get_pixmap(matrix=pdf.Matrix(1.6,1.6)).save(str(dest/(name+".png")))
        if booklet:
            doc.set_toc([[1,s["title"],i] for i,s in enumerate(specs,1)])
            doc.subset_fonts()
            doc.save(str(targets[-1]),garbage=4,deflate=True)
    return targets


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("spec",type=Path,help="JSON list of diagrams")
    cli.add_argument("output",type=Path)
    cli.add_argument("--pdf",action="store_true")
    args=cli.parse_args()
    try:
        for result in render(json.loads(args.spec.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_items),args.output,booklet=args.pdf,base=args.spec.resolve().parent):
            print(result)
    except (KeyError,ValueError,TypeError,OSError,RuntimeError) as exc:
        cli.error(str(exc))
