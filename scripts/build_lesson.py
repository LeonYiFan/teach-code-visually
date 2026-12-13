"""Build a local, printable Chinese code lesson from a JSON plan. Do not execute source code."""
import argparse
import base64
from collections import Counter
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

STYLES = Path(__file__).resolve().parents[1] / "assets" / "lesson.css"
MIMES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
         ".webp": "image/webp", ".svg": "image/svg+xml"}


def e(x):
    return escape(str(x), quote=True)


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def listing(title, lines, start=None):
    kind = "added" if start is None else "source"
    parts = [f'<section class="{kind}"><small>{e(title)}</small><div class="listing">']
    for i, s in enumerate(lines):
        num = "" if start is None else f"<i>{start + i}</i>"
        cls = ' class="comment"' if s.lstrip().startswith(("#", "//", "-- ")) else ""
        parts.append(f'<div class="row">{num}<span{cls}>{e(s)}</span></div>')
    return "".join(parts) + "</div></section>"


ROLES = {"source":"原色底图", "points":"纯点图 · 无底图", "overlay":"底图叠加", "schematic":"原理示意"}


def panel_label(obj):
    if "role" not in obj:
        return obj["title"]
    role = obj["role"]
    check(role in ROLES and "image" in obj, "图片 role 请用 source、points、overlay 或 schematic。")
    if role == "source":
        check(Path(obj["image"]).suffix.lower()==".png", "原色核验需使用无透明通道的灰度或 RGB PNG。")
    return "  /  ".join(filter(None, (ROLES[role], obj["title"])))


def check_source_png(path):
    """Reject lossy conversions before decoding a display-level PNG."""
    check(path.is_file() and path.suffix.lower() == ".png", "请提供本地灰度或 RGB PNG 底图。")
    with path.open("rb") as stream:
        head = stream.read(26)
        check(len(head)==26 and head[:16]==b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
              and head[24]==8 and head[25] in (0, 2),
              "底图需为 8 位灰度或 RGB PNG。请保留原件并单独提供已核对的显示图。")
        w, h = int.from_bytes(head[16:20],"big"), int.from_bytes(head[20:24],"big")
        check(0 < w*h <= 36_000_000, "请先选取尺寸适合讲义的显示层，并核实对应的像素比例。")
        stream.seek(8)
        while True:
            header = stream.read(8)
            check(len(header)==8, "PNG 文件不完整。")
            chunk = header[4:]
            check(chunk not in (b"tRNS", b"acTL"), "底图请使用无透明通道的静态 PNG。")
            if chunk==b"IDAT":
                break
            stream.seek(int.from_bytes(header[:4],"big")+4, 1)
    return w,h


def panel(obj, base):
    label = panel_label(obj)
    out = [f'<div class="panel"><h3>{e(label)}</h3>']
    check(("image" in obj) != ("table" in obj), "每个面板需要 image 或 table 其中一个")
    if "image" in obj:
        path = base / obj["image"]
        if obj.get("role") == "source":
            check_source_png(path)
        mime = MIMES.get(path.suffix.lower())
        check(mime, f"图片格式不支持 {path.name}")
        data = base64.b64encode(path.read_bytes()).decode()
        out.append(f'<img src="data:{mime};base64,{data}" alt="{e(obj.get("alt", label))}">')
    else:
        rows = obj["table"]
        check(rows and rows[0] and all(isinstance(row, list) and len(row) == len(rows[0])
                                    for row in rows), "表格行列数不一致")
        marks = {tuple(m) for m in obj.get("mark", [])}
        for i, j in marks:
            check(0 <= i < len(rows) and 0 <= j < len(rows[0]), f"标记越界 {i}, {j}")
        out.append("<table>")
        for i, row in enumerate(rows):
            tag = "th" if i == 0 else "td"
            out.append("<tr>")
            for j, val in enumerate(row):
                cls = ' class="selected"' if (i, j) in marks else ""
                out.append(f"<{tag}{cls}>{e(val)}</{tag}>")
            out.append("</tr>")
        out.append("</table>")
    return "".join(out) + "</div>"


def build(plan, base):
    name = plan["title"]
    pages = plan["pages"]
    check(pages, "需要至少一页")
    coverage = plan.get("coverage", "full")
    check(coverage in ("full", "selected"), "coverage 应为 full 或 selected。")
    label = "原代码节选" if coverage == "selected" else "原代码"
    sources = {key: (base / val).read_text(encoding="utf-8-sig").splitlines()
               for key, val in plan.get("sources", {}).items()}
    used = {key: [] for key in sources}
    exports = set()

    def section(b):
        if "code" in b:
            key, first, last = b["code"]
            src = sources[key]
            check(1 <= first <= last <= len(src), f"{key} 行号越界 {first}–{last}")
            used[key].extend(range(first, last + 1))
            return listing(f"{label}　/　{key}　·　第 {first}–{last} 行", src[first-1:last], first)
        if "added" in b:
            return listing("补充代码　/　" + b["label"], b["added"].splitlines())
        if "h" in b:
            return f'<h2>{e(b["h"])}</h2>'
        if "p" in b:
            return f'<p>{e(b["p"])}</p>'
        if "note" in b:
            return f'<aside><strong>{e(b["note"])}</strong><p>{e(b["text"])}</p></aside>'
        if "panels" in b:
            count = len(b["panels"])
            check(count in (1, 2) and b.get("tag") and b.get("caption"), "配图需要 1–2 个面板、来源标签和读图说明")
            attr = ""
            if "export" in b:
                tag = b["export"]
                check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,70}", tag)
                      and tag.lower() not in exports, f"图名重复或无效 {tag}")
                exports.add(tag.lower())
                attr = f' data-export="{tag}"'
            items = "".join(panel(item, base) for item in b["panels"])
            return (f'<figure{attr}><div class="tag">{e(b["tag"])}</div>'
                    f'<div class="panels" style="--cols:{count}">{items}</div>'
                    f'<figcaption>{e(b["caption"])}</figcaption></figure>')
        raise ValueError(f"无法识别的版块 {list(b)}")

    doc = ['<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width,initial-scale=1">',
           '''<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">''',
           f'<title>{e(name)}</title><style>{STYLES.read_text(encoding="utf-8")}</style></head><body>']
    for n, page in enumerate(pages, 1):
        body = "".join(section(b) for b in page["blocks"])
        refs = []
        for label, url in page.get("links", []):
            check(urlsplit(url).scheme in ("https", "http") and urlsplit(url).netloc, "请给出完整网页链接")
            refs.append(f'<a href="{e(url)}">{e(label)}</a>')
        nav = "<nav>参考" + "".join(refs) + "</nav>" if refs else ""
        doc.append(f'''<article class="page"><header><strong>{e(name)}</strong>{e(page.get("part",""))}</header>
<main><h1>{e(page["title"])}</h1><p class="lead">{e(page["lead"])}</p>{body}{nav}</main>
<footer><span>{e(page.get("foot",plan.get("foot","")))}</span><b>{n:02d} / {len(pages):02d}</b></footer></article>''')
    for key, lines in sources.items():
        expected = list(range(1, len(lines) + 1))
        actual = used[key]
        if coverage == "selected":
            check(not lines or actual, f"{key} 未收录任何原代码。请至少选择一段或从本册源文件清单移除。")
            check(actual == sorted(set(actual)), f"{key} 节选行号须严格递增，不能重复或倒序。")
            print(f"{key} 已按序节选 {len(actual)} / {len(lines)} 行")
            continue
        if actual != expected:
            missing = sorted(set(expected) - set(actual))
            duplicate = sorted(k for k, v in Counter(actual).items() if v > 1)
            raise ValueError(f"{key} 请按原顺序各覆盖一次。缺行 {missing[:15]}，重复 {duplicate[:15]}")
        print(f"{key} 已依次覆盖 {len(lines)} 行")
    return "".join(doc) + "</body></html>", sources


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plan", type=Path)
    ap.add_argument("output", type=Path, help="New or empty private output directory")
    ap.add_argument("--render", action="store_true", help="Create PDF and named figure PNGs via PyMuPDF")
    ap.add_argument("--proof", action="store_true", help="Render and also make page previews")
    args = ap.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
    html, sources = build(plan, args.plan.resolve().parent)
    out = args.output.resolve()
    if out.exists() and any(out.iterdir()):
        raise SystemExit("请选择新的空输出目录，防止覆盖已有文件。")
    out.mkdir(exist_ok=True, parents=True)
    path = out / "lesson.html"
    path.write_text(html, encoding="utf-8")
    print(f'{len(plan["pages"])} 页  {path}')
    if args.render or args.proof:
        try:
            from print_lesson import render
        except ImportError as err:
            raise RuntimeError("HTML 已生成。直接导出 PDF 和插图需要 PyMuPDF，亦可用浏览器打印 HTML。") from err
        render(plan, sources, args.plan.resolve().parent, out, args.proof)
        print(out / "lesson.pdf")


if __name__ == "__main__":
    main()
