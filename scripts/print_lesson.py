"""Direct PDF renderer used by build_lesson.py. Needs PyMuPDF, no browser."""
import re
from functools import lru_cache
from build_lesson import panel_label
try:
    import pymupdf as pdf
except ImportError:
    import fitz as pdf

W, H, X, WIDTH = 595, 842, 30, 535
INK, MUTED, BLUE, GREEN = "142f47", "49677a", "1e527f", "00766b"
FONTS = {k: pdf.Font(k) for k in ["helv", "hebo", "cour"]}


@lru_cache(None)
def rgb(color):
    return tuple(b / 255 for b in bytes.fromhex(color))


def measure(s, size, face="helv"):
    return FONTS[face].text_length(str(s), fontsize=size)


def split(s, width, size, face="helv"):
    result = []
    for part in str(s).expandtabs(4).split("\n"):
        buf = ""
        for token in re.findall(r"(?:[A-Za-z0-9_.]+|.)[。！？，：、；）》”」】]*", part):
            if buf and measure(buf + token, size, face) > width:
                result.append(buf)
                buf = ""
            for char in token:
                if buf and measure(buf + char, size, face) > width:
                    result.append(buf)
                    buf = ""
                buf += char
        result.append(buf)
    return result


class Page:
    def __init__(self, doc, num):
        self.p = doc.new_page(width=W, height=H)
        self.num = num
        self.y = 55
        self.exports = []

    def box(self, x, y, w, h, color):
        self.p.draw_rect((x, y, x+w, y+h), color=None, fill=rgb(color), width=0)

    def label(self, x, y, s, size, color=INK, face="helv", align=0, limit=WIDTH):
        if not str(s).strip():
            return
        w = measure(s, size, face)
        if w > limit + 0.1:
            size *= limit / w
            w = limit
        if size < 8 or x - w*align < 0 or x + w*(1-align) > W+1:
            raise ValueError(f"第 {self.num} 页的标签过长，请缩短或分行 {s}")
        tw = pdf.TextWriter(self.p.rect)
        tw.append((x-w*align, y), str(s), font=FONTS[face], fontsize=size)
        tw.write_text(self.p, color=rgb(color), render_mode=2 if face == "hebo" else 0)

    def paragraph(self, s, size=12, color=INK, face="helv", inset=0, gap=7):
        for line in split(s, WIDTH-2*inset, size, face):
            self.label(X+inset, self.y+size, line, size, color, face)
            self.y += size*1.52
        self.y += gap

    def code(self, b, sources, selected=False):
        orig = "code" in b
        if orig:
            key, a, z = b["code"]
            lines = sources[key][a-1:z]
            label = "原代码节选" if selected else "原代码"
            title = f"{label}   /   {key}　·　第 {a}–{z} 行"
        else:
            title = "补充代码   /   " + b["label"]
            lines = b["added"].splitlines()
        self.paragraph(title, 10.5, GREEN if orig else "684095", "hebo", gap=4)
        offset = 43 if orig else 12
        rows = []
        for j, s in enumerate(lines):
            col = GREEN if s.lstrip().startswith(("#", "//", "-- ")) else "163b5d"
            for k, part in enumerate(split(s, WIDTH-offset-11, 10.3, "cour")):
                rows.append((a+j if orig and k == 0 else "", part, col))
        self.box(X, self.y, WIDTH, len(rows)*15.2+16, "edf4f8" if orig else "f4f1fb")
        self.y += 8
        for num, line, color in rows:
            self.label(X+30, self.y+10.4, num, 9, MUTED, "cour", 1, 28)
            self.label(X+offset, self.y+10.4, line, 10.3, color, "cour")
            self.y += 15.2
        self.y += 19

    def panel(self, item, x, w, base):
        self.label(x+w/2, self.y+13, panel_label(item), 12.2, INK, "hebo", .5, w-4)
        top = self.y+22
        if "image" in item:
            path = base / item["image"]
            if path.suffix.lower() == ".svg":
                with pdf.open(str(path)) as svg:
                    pix = svg[0].get_pixmap(matrix=pdf.Matrix(2, 2))
            else:
                pix = pdf.Pixmap(str(path))
            h = min(365, w*pix.height/pix.width)
            self.p.insert_image((x,top,x+w,top+h), pixmap=pix, keep_proportion=True)
            return top+h
        marks = {tuple(m) for m in item.get("mark", [])}
        for i, row in enumerate(item["table"]):
            cw = w/len(row)
            if cw < 36:
                raise ValueError(f"第 {self.num} 页的表格过宽，请减少列数或拆开面板")
            cells = [split(s, cw-8, 10.7, "hebo") for s in row]
            ht = max(map(len, cells))*14 + 12
            for j, cell in enumerate(cells):
                pick = (i, j) in marks
                bg = "ffe9ec" if pick else ("e0ebf3" if not i else "f0f5f8")
                self.box(x+j*cw+1, top+1, cw-2, ht-2, bg)
                for k, s in enumerate(cell):
                    self.label(x+(j+.5)*cw, top+ht/2+4+14*(k-(len(cell)-1)/2), s, 10.7,
                               "bb293d" if pick else INK, "hebo" if pick or not i else "helv", .5, cw-6)
            top += ht
        return top

    def block(self, b, sources, base, selected=False):
        if "code" in b or "added" in b:
            self.code(b, sources, selected)
        elif "h" in b:
            self.paragraph(b["h"], 14.4, INK, "hebo", gap=5)
        elif "p" in b:
            self.paragraph(b["p"])
        elif "note" in b:
            ht = 25 + 17.48*len(split(b["text"], WIDTH-24, 11.5)) + 18.24*len(split(b["note"], WIDTH-24, 12, "hebo"))
            self.box(X, self.y, WIDTH, ht, "e1f4ee")
            self.y += 10
            self.paragraph(b["note"], 12, GREEN, "hebo", inset=12, gap=4)
            self.paragraph(b["text"], 11.5, inset=12, gap=21)
        elif "panels" in b:
            top = self.y
            self.y += 5
            self.paragraph(b["tag"], 10.5, GREEN, "hebo", gap=5)
            width = (WIDTH+14)/len(b["panels"])-14
            self.y = max(self.panel(p, X+j*(width+14), width, base) for j,p in enumerate(b["panels"])) + 8
            self.paragraph(b["caption"], 11.3, MUTED)
            if b.get("export"):
                self.exports.append((b["export"], (X-4, top, W-X+4, self.y)))
            self.y += 7

    def fill(self, plan, page, sources, base):
        self.label(X, 30, plan["title"], 11.1, GREEN, "hebo", limit=WIDTH*.59)
        self.label(W-X, 30, page.get("part", ""), 10, MUTED, "hebo", 1, WIDTH*.39)
        self.box(X, 40, WIDTH, 1, "ccdee6")
        self.paragraph(page["title"], 20, INK, "hebo", gap=4)
        self.paragraph(page["lead"], 12.2, MUTED, gap=11)
        for block in page["blocks"]:
            self.block(block, sources, base, plan.get("coverage") == "selected")
        x = X
        for label, uri in page.get("links", []):
            w = measure(label, 10)
            if x+w > W-X:
                x = X
                self.y += 17
            self.label(x, self.y+11, label, 10, BLUE)
            self.p.insert_link({"kind": pdf.LINK_URI, "from": pdf.Rect(x,self.y,x+w,self.y+14), "uri": uri})
            x += w+23
        if page.get("links"):
            self.y += 17
        if self.y > 796:
            raise ValueError(f"第 {self.num} 页超出 A4 约 {self.y-796:.0f} pt。请拆页后再导出。")
        self.box(X, 800, WIDTH, 1, "ccdee6")
        self.label(X, 820, page.get("foot", plan.get("foot", "")), 9.4, MUTED, limit=WIDTH-84)
        self.label(W-X, 820, f'{self.num:02d} / {len(plan["pages"]):02d}', 10, INK, "hebo", 1)


def render(plan, sources, base, out, proof):
    jobs = []
    with pdf.open() as doc:
        doc.set_metadata({"title": plan["title"]})
        for n, page in enumerate(plan["pages"], 1):
            sheet = Page(doc, n)
            sheet.fill(plan, page, sources, base)
            jobs.extend((n-1, name, area) for name, area in sheet.exports)
        doc.set_toc([[1, row["title"], n] for n, row in enumerate(plan["pages"], 1)])
        doc.subset_fonts()
        doc.save(str(out/"lesson.pdf"), garbage=4, deflate=True)
    with pdf.open(str(out/"lesson.pdf")) as doc:
        for i, tag, crop in jobs:
            doc[i].get_pixmap(matrix=pdf.Matrix(3,3), clip=pdf.Rect(crop)).save(str(out/(tag+".png")))
        if proof:
            (out/"proof").mkdir(exist_ok=True)
            for i, page in enumerate(doc, 1):
                page.get_pixmap(matrix=pdf.Matrix(1.25,1.25)).save(str(out/"proof"/f"{i:02d}.png"))
