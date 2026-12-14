"""Build a human-voiced, publication-grade HTML + PDF code lesson from lesson.json.

Never executes user source scripts. Pure Python 3 stdlib for HTML; optional local
Chrome/Edge (--pdf) for paginated PDF export and PyMuPDF (--preview / footer / TOC).
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter
from html import escape
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

SKILL_DIR = Path(__file__).resolve().parents[1]
STYLES = SKILL_DIR / "assets" / "lesson.css"
MIMES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
}
ROLES = {
    "source": "原色底图",
    "points": "纯点图 · 无底图",
    "overlay": "底图叠加",
    "schematic": "原理示意",
}
CALLOUT_META = {
    "concept": ("原理要点", "concept"),
    "analogy": ("打个比方", "analogy"),
    "tip": ("实战提示", "tip"),
    "pitfall": ("容易踩的坑", "pitfall"),
    "summary": ("小结", "summary"),
    "takeaway": ("结论", "takeaway"),
}

R_KEYWORDS = (
    "if", "else", "for", "in", "while", "repeat", "function", "return", "next", "break",
    "TRUE", "FALSE", "NULL", "NA", "NaN", "Inf", "library", "require", "source", "setwd",
)
PY_KEYWORDS = (
    "def", "class", "import", "from", "as", "if", "elif", "else", "for", "in", "while",
    "return", "with", "try", "except", "finally", "raise", "pass", "break", "continue",
    "True", "False", "None", "and", "or", "not", "is", "lambda", "yield", "async", "await",
)
BASH_KEYWORDS = (
    "if", "then", "else", "fi", "for", "do", "done", "export", "cd", "echo", "python",
    "python3", "Rscript", "pip",
)

R_TOKEN_RE = re.compile(
    r"(?P<com>#[^\n]*)"
    r"|(?P<str>\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*')"
    r"|(?P<ns>[A-Za-z_.][A-Za-z0-9_.]*(?=::))"
    r"|(?P<fn>[A-Za-z_.][A-Za-z0-9_.]*(?=\s*\())"
    r"|(?P<op><-|->|<<-|%>%|\|>|::|\$|==|!=|<=|>=|&&|\|\|)"
    r"|(?P<num>\b\d+(?:\.\d+)?L?\b)"
    r"|(?P<id>\b[A-Za-z_.][A-Za-z0-9_.]*\b)"
)
PY_TOKEN_RE = re.compile(
    r"(?P<com>#[^\n]*)"
    r"|(?P<str>\"\"\"[\s\S]*?\"\"\"|'''[\s\S]*?'''|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*')"
    r"|(?P<fn>[A-Za-z_][A-Za-z0-9_]*(?=\s*\())"
    r"|(?P<op>==|!=|<=|>=|:=|->|\*\*|//)"
    r"|(?P<num>\b\d+(?:\.\d+)?\b)"
    r"|(?P<id>\b[A-Za-z_][A-Za-z0-9_]*\b)"
)
BASH_TOKEN_RE = re.compile(
    r"(?P<com>#[^\n]*)"
    r"|(?P<str>\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*')"
    r"|(?P<var>\$\{?[A-Za-z_][A-Za-z0-9_]*\}?)"
    r"|(?P<fn>(?<!\S)--?[A-Za-z0-9_-]+)"
    r"|(?P<num>\b\d+(?:\.\d+)?\b)"
    r"|(?P<id>\b[A-Za-z_][A-Za-z0-9_-]*\b)"
)


def e(x) -> str:
    return escape(str(x), quote=True)


def check(ok, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def check_source_png(path: Path) -> tuple[int, int]:
    """Validate that a raw source image PNG is an 8-bit static grayscale or RGB image without alpha."""
    check(path.is_file() and path.suffix.lower() == ".png", "请提供本地灰度或 RGB PNG 底图。")
    with path.open("rb") as stream:
        head = stream.read(26)
        check(
            len(head) == 26
            and head[:16] == b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
            and head[24] == 8
            and head[25] in (0, 2),
            "底图需为 8 位灰度或 RGB PNG。请保留原件并单独提供已核对的显示图。",
        )
        w, h = int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
        check(0 < w * h <= 36_000_000, "请先选取尺寸适合讲义的显示层，并核实对应的像素比例。")
        stream.seek(8)
        while True:
            header = stream.read(8)
            check(len(header) == 8, "PNG 文件不完整。")
            chunk = header[4:]
            check(chunk not in (b"tRNS", b"acTL"), "底图请使用无透明通道的静态 PNG。")
            if chunk == b"IDAT":
                break
            stream.seek(int.from_bytes(header[:4], "big") + 4, 1)
    return w, h


def infer_lang(filename: str | None, explicit: str | None = None) -> str:
    if explicit:
        return explicit.lower()
    if not filename:
        return "r"
    ext = Path(filename).suffix.lower()
    if ext == ".py":
        return "python"
    if ext in (".sh", ".bash", ".ps1", ".zsh"):
        return "bash"
    return "r"


def highlight_line(line: str, lang: str) -> str:
    if lang == "python":
        pat, kws = PY_TOKEN_RE, PY_KEYWORDS
    elif lang == "bash":
        pat, kws = BASH_TOKEN_RE, BASH_KEYWORDS
    else:
        pat, kws = R_TOKEN_RE, R_KEYWORDS

    out = []
    pos = 0
    for m in pat.finditer(line):
        if m.start() > pos:
            out.append(e(line[pos : m.start()]))
        kind = m.lastgroup
        tok = m.group()
        if kind == "com":
            out.append(f'<span class="tok-com">{e(tok)}</span>')
        elif kind == "str":
            out.append(f'<span class="tok-str">{e(tok)}</span>')
        elif kind == "ns":
            out.append(f'<span class="tok-var">{e(tok)}</span>')
        elif kind == "fn":
            cls = "tok-kw" if tok in kws else "tok-fn"
            out.append(f'<span class="{cls}">{e(tok)}</span>')
        elif kind == "op":
            out.append(f'<span class="tok-op">{e(tok)}</span>')
        elif kind == "num":
            out.append(f'<span class="tok-num">{e(tok)}</span>')
        elif kind == "var":
            out.append(f'<span class="tok-var">{e(tok)}</span>')
        elif kind == "id":
            if tok in kws:
                out.append(f'<span class="tok-kw">{e(tok)}</span>')
            else:
                out.append(e(tok))
        else:
            out.append(e(tok))
        pos = m.end()
    if pos < len(line):
        out.append(e(line[pos:]))
    return "".join(out)


INLINE_TOKEN_RE = re.compile(
    r"`([^`]+)`"
    r"|\[([^\]]+)\]\((https?://[^)\s]+)\)"
    r"|\*\*([^*]+)\*\*"
    r"|\*([^*\n]+)\*"
)


def render_inline(text: str) -> str:
    """Safely render basic inline Markdown (**bold**, *italic*, `code`, [links](url)) with nesting."""
    s = str(text)
    out = []
    pos = 0
    for m in INLINE_TOKEN_RE.finditer(s):
        if m.start() > pos:
            out.append(e(s[pos : m.start()]).replace("\n", "<br>"))
        if m.group(1) is not None:
            out.append(f'<code class="inline-code">{e(m.group(1))}</code>')
        elif m.group(2) is not None and m.group(3) is not None:
            url = m.group(3)
            check(urlsplit(url).scheme in ("http", "https") and urlsplit(url).netloc, f"无效链接 {url}")
            out.append(f'<a href="{e(url)}" target="_blank" rel="noopener">{e(m.group(2))}</a>')
        elif m.group(4) is not None:
            out.append(f"<strong>{render_inline(m.group(4))}</strong>")
        elif m.group(5) is not None:
            out.append(f"<em>{render_inline(m.group(5))}</em>")
        pos = m.end()
    if pos < len(s):
        out.append(e(s[pos:]).replace("\n", "<br>"))
    return "".join(out)


def render_paragraphs(text: str) -> str:
    parts = [p.strip() for p in re.split(r"\n\s*\n", str(text).strip()) if p.strip()]
    if not parts:
        return ""
    return "".join(f"<p>{render_inline(p)}</p>" for p in parts)


def _strip_ns_tag(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def _local_len(text: str) -> float:
    total = 0.0
    for ch in text:
        total += 1.0 if ord(ch) > 127 else 0.55
    return total


def process_svg(path: Path, svg_idx: int) -> tuple[str, list[str]]:
    """Validate an SVG, namespace internal IDs so inline SVGs never collide, and return markup + warnings."""
    raw = path.read_text(encoding="utf-8-sig")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ValueError(f"SVG XML 解析失败 {path.name}: {exc}") from exc

    check(_strip_ns_tag(root.tag) == "svg", f"根元素不是 <svg>: {path.name}")
    vb = root.attrib.get("viewBox") or root.attrib.get("viewbox")
    check(vb, f"SVG 缺少 viewBox 属性: {path.name}")
    nums = [float(x) for x in re.split(r"[\s,]+", vb.strip()) if x]
    check(len(nums) == 4 and nums[2] > 0 and nums[3] > 0, f"SVG viewBox 无效 ({vb}): {path.name}")

    warnings: list[str] = []
    text_positions: list[tuple[float, float, str]] = []
    for elem in root.iter():
        tname = _strip_ns_tag(elem.tag)
        if tname == "text":
            fs = elem.attrib.get("font-size", "")
            if fs:
                m = re.match(r"^\s*([0-9]+(?:\.[0-9]+)?)", fs)
                if m and float(m.group(1)) < 10.0:
                    warnings.append(f"{path.name}: 字号偏小 ({fs})")
            txt = "".join(elem.itertext()).strip()
            try:
                tx = float(elem.attrib.get("x", "nan"))
                ty = float(elem.attrib.get("y", "nan"))
                if txt and tx == tx and ty == ty:
                    for ox, oy, otxt in text_positions:
                        if abs(tx - ox) < 2 and abs(ty - oy) < 4:
                            warnings.append(f"{path.name}: 文字坐标高度接近 '{otxt}' vs '{txt}'")
                    text_positions.append((tx, ty, txt[:18]))
                    if tx + _local_len(txt) * 11 > nums[2] + 40 and elem.attrib.get("text-anchor", "start") == "start":
                        warnings.append(f"{path.name}: 长文本可能接近右边界 '{txt[:20]}'")
            except ValueError:
                pass

    cleaned = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", raw, flags=re.IGNORECASE)
    cleaned = re.sub(r"<!DOCTYPE[^>]*>\s*", "", cleaned, flags=re.IGNORECASE)

    ids = set(re.findall(r'\bid="([^"]+)"', cleaned))
    prefix = f"s{svg_idx}_"
    for old_id in sorted(ids, key=len, reverse=True):
        new_id = prefix + old_id
        cleaned = re.sub(rf'\bid="{re.escape(old_id)}"', f'id="{new_id}"', cleaned)
        cleaned = re.sub(rf"url\(#{re.escape(old_id)}\)", f"url(#{new_id})", cleaned)
        cleaned = re.sub(rf'href="#{re.escape(old_id)}"', f'href="#{new_id}"', cleaned)

    def _patch_open_tag(match: re.Match) -> str:
        attrs = match.group(1)
        attrs = re.sub(r'\s(?:width|height)\s*=\s*"[^"]*"', "", attrs)
        return f'<svg{attrs} style="width:100%;height:auto;max-width:100%;display:block;">'

    cleaned = re.sub(r"<svg\b([^>]*)>", _patch_open_tag, cleaned, count=1)
    return cleaned, warnings


def normalize_plan(plan: dict) -> dict:
    """Normalize either modern `sections` plans or legacy `pages` plans."""
    if "sections" in plan:
        return plan
    if "pages" in plan:
        sections = []
        for idx, p in enumerate(plan["pages"], 1):
            sections.append(
                {
                    "id": p.get("id", f"sec-{idx}"),
                    "part": p.get("part", ""),
                    "title": p["title"],
                    "lead": p.get("lead", ""),
                    "blocks": p.get("blocks", []),
                    "links": p.get("links", []),
                    "page_break": idx > 1 and bool(p.get("page_break", False)),
                }
            )
        out = dict(plan)
        out["sections"] = sections
        out.setdefault("coverage", plan.get("coverage", "full"))
        return out
    raise ValueError("plan.json 必须包含 `sections`（新版）或 `pages`（兼容旧版）。")


def render_table_html(obj: dict) -> str:
    if "table" in obj and isinstance(obj["table"], list):
        rows = obj["table"]
        check(rows and rows[0] and all(isinstance(r, list) and len(r) == len(rows[0]) for r in rows), "表格列数不一致")
        headers = rows[0]
        body_rows = rows[1:]
    else:
        headers = obj.get("headers", [])
        body_rows = obj.get("rows", [])
        check(headers and all(isinstance(r, list) and len(r) == len(headers) for r in body_rows), "表格列数不一致")

    hi_cols = set(obj.get("highlight_cols", []))
    marks = {tuple(m) for m in obj.get("mark", [])}
    out = ['<div class="table-wrap"><table class="data-table"><thead><tr>']
    for j, h in enumerate(headers):
        cls_list = []
        if j in hi_cols:
            cls_list.append("col-hi")
        if (0, j) in marks:
            cls_list.append("cell-mark")
        cls = f' class="{" ".join(cls_list)}"' if cls_list else ""
        out.append(f"<th{cls}>{render_inline(h)}</th>")
    out.append("</tr></thead><tbody>")
    for r_idx, row in enumerate(body_rows, 1):
        out.append("<tr>")
        for j, val in enumerate(row):
            cls_list = []
            if j in hi_cols:
                cls_list.append("col-hi")
            if (r_idx, j) in marks:
                cls_list.append("cell-mark")
            cls = f' class="{" ".join(cls_list)}"' if cls_list else ""
            out.append(f"<td{cls}>{render_inline(val)}</td>")
        out.append("</tr>")
    out.append("</tbody></table>")
    if obj.get("caption"):
        out.append(f'<div class="table-caption">{render_inline(obj["caption"])}</div>')
    out.append("</div>")
    return "".join(out)


def render_output_box(out_val, default_label: str = "控制台输出示意") -> str:
    if isinstance(out_val, dict):
        label = out_val.get("label", default_label)
        text = out_val.get("text", "")
    else:
        label = default_label
        text = str(out_val)
    return (
        '<div class="output-block">'
        f'<div class="output-label"><span>{e(label)}</span></div>'
        f'<pre class="output-pre">{e(text)}</pre>'
        "</div>"
    )


def render_code_listing(
    title_file: str,
    lines: list[str],
    start: int | None,
    lang: str,
    caption: str | None = None,
    line_marks: dict | None = None,
) -> str:
    line_marks = line_marks or {}
    range_label = ""
    if start is not None:
        end = start + len(lines) - 1
        range_label = f'<span class="code-range">L{start}–{end}</span>'
    cap_html = f'<span class="code-caption">{e(caption)}</span>' if caption else ""

    parts = [
        '<div class="code-block-wrap">',
        '<div class="code-head">',
        f'<div class="code-head-left"><span class="code-file">{e(title_file)}</span>{range_label}{cap_html}</div>',
        '<button type="button" class="copy-btn" onclick="copyCode(this)">复制</button>',
        "</div>",
        '<div class="code-body">',
    ]
    for offset, raw_line in enumerate(lines):
        lineno = (start + offset) if start is not None else (offset + 1)
        marks = line_marks.get(lineno, []) if start is not None else line_marks.get(("added", lineno), [])
        cls = "code-line"
        if start is None:
            cls += " no-num"
        if marks:
            cls += " marked"
        ln_html = f'<span class="ln">{start + offset}</span>' if start is not None else '<span aria-hidden="true"></span>'
        badges_html = ""
        if marks:
            pills = "".join(f'<span class="mark-pill">{m}</span>' for m in marks)
            badges_html = f'<span class="line-badges">{pills}</span>'
        hl = highlight_line(raw_line, lang)
        parts.append(f'<div class="{cls}">{ln_html}<span class="code-text">{hl if hl else " "}</span>{badges_html}</div>')
    parts.append("</div></div>")
    return "".join(parts)


def build(plan: dict, base: Path) -> tuple[str, dict[str, list[str]] | list[dict], list[str]]:
    plan = normalize_plan(plan)
    title = plan["title"]
    sections = plan["sections"]
    check(sections, "需要至少一个章节（sections）。")
    coverage = plan.get("coverage", "selected")
    check(coverage in ("full", "selected"), "coverage 应为 full 或 selected。")

    sources: dict[str, list[str]] = {
        key: (base / val).read_text(encoding="utf-8-sig").splitlines()
        for key, val in plan.get("sources", {}).items()
    }
    used: dict[str, list[int]] = {key: [] for key in sources}
    warnings: list[str] = []
    svg_counter = 0

    def extract_lines(key: str, first: int, last: int) -> list[str]:
        check(key in sources, f"sources 中未注册源文件: {key}")
        src = sources[key]
        check(1 <= first <= last <= len(src), f"{key} 行号越界: {first}–{last} (总计 {len(src)} 行)")
        used[key].extend(range(first, last + 1))
        return src[first - 1 : last]

    def load_image_markup(rel_path: str, alt: str, max_height: int | None = None, is_source: bool = False) -> str:
        nonlocal svg_counter
        img_path = (base / rel_path).resolve()
        check(img_path.is_file(), f"找不到图片文件: {rel_path}")
        suffix = img_path.suffix.lower()
        if is_source:
            check_source_png(img_path)
        if suffix == ".svg":
            svg_counter += 1
            svg_html, svg_warns = process_svg(img_path, svg_counter)
            warnings.extend(svg_warns)
            return svg_html
        mime = MIMES.get(suffix)
        check(mime, f"不支持的图片格式: {img_path.name}")
        b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
        style = f' style="max-height:{int(max_height)}px"' if max_height else ""
        return f'<img src="data:{mime};base64,{b64}" alt="{e(alt)}"{style}>'

    def render_figure_panel(panel: dict) -> str:
        ptitle = panel.get("title", "")
        is_source = False
        if "role" in panel:
            role = panel["role"]
            check(role in ROLES, f"无效的图片 role: {role}")
            is_source = role == "source"
            prefix = ROLES[role]
            ptitle = f"{prefix} / {ptitle}" if ptitle else prefix

        check(("image" in panel) != ("table" in panel), "每个面板必须包含 image 或 table 之一。")
        head_html = f'<div class="panel-title">{render_inline(ptitle)}</div>' if ptitle else ""
        if "image" in panel:
            alt = panel.get("alt", ptitle or Path(panel["image"]).name)
            media = load_image_markup(panel["image"], alt, panel.get("max_height"), is_source=is_source)
            media_html = f'<div class="panel-media">{media}</div>'
        else:
            media_html = render_table_html(panel)
        return f'<div class="panel-box">{head_html}{media_html}</div>'

    def render_block(b: dict) -> str:
        if "h" in b:
            lvl = 3 if b.get("level") == 3 else 2
            return f'<h{lvl} class="block-h">{render_inline(b["h"])}</h{lvl}>'
        if "p" in b:
            return render_paragraphs(b["p"])
        if "bullets" in b:
            items = "".join(f"<li>{render_inline(item)}</li>" for item in b["bullets"])
            return f'<ul class="rich-list">{items}</ul>'
        if "steps" in b:
            lis = []
            for idx, item in enumerate(b["steps"], 1):
                if isinstance(item, str):
                    body_html = f"<div>{render_inline(item)}</div>"
                else:
                    t = f'<div class="step-item-title">{render_inline(item["title"])}</div>' if item.get("title") else ""
                    body_html = f'<div>{t}<div>{render_inline(item.get("body", ""))}</div></div>'
                lis.append(f'<li><span class="step-idx">{idx}</span>{body_html}</li>')
            return f'<ol class="step-list">{"".join(lis)}</ol>'
        if "callout" in b or "note" in b:
            ctype = b.get("callout", "tip")
            tag_text, cls = CALLOUT_META.get(ctype, ("提示", "tip"))
            ctitle = b.get("title") or b.get("note", "")
            content = ""
            if "body" in b or "text" in b:
                content += render_paragraphs(b.get("body", b.get("text", "")))
            if "items" in b:
                lis = "".join(f"<li>{render_inline(it)}</li>" for it in b["items"])
                content += f'<ul class="rich-list">{lis}</ul>'
            return (
                f'<aside class="callout callout-{cls}">'
                f'<div class="callout-title"><span class="callout-tag">{e(tag_text)}</span>'
                f'<span>{render_inline(ctitle)}</span></div>{content}</aside>'
            )
        if "output" in b:
            return render_output_box(b["output"], b.get("label", "控制台输出示意"))
        if "compare" in b:
            cmp_obj = b["compare"]
            heading = f'<div class="compare-heading">{render_inline(cmp_obj["title"])}</div>' if cmp_obj.get("title") else ""
            if "cards" in cmp_obj:
                cards = cmp_obj["cards"]
                cols = cmp_obj.get("cols", min(len(cards), 3) or 1)
                c_html = []
                for card in cards:
                    acc = card.get("accent", "teal")
                    badge = f'<span class="compare-badge">{e(card["badge"])}</span>' if card.get("badge") else ""
                    sub = f'<div class="compare-sub">{render_inline(card["subtitle"])}</div>' if card.get("subtitle") else ""
                    pts = "".join(f"<li>{render_inline(pt)}</li>" for pt in card.get("points", []))
                    c_html.append(
                        f'<div class="compare-card accent-{e(acc)}">{badge}'
                        f'<h4>{render_inline(card["title"])}</h4>{sub}<ul>{pts}</ul></div>'
                    )
                return f'<div class="compare-wrap">{heading}<div class="compare-grid" style="--cols:{cols}">{"".join(c_html)}</div></div>'
            return f'<div class="compare-wrap">{heading}{render_table_html(cmp_obj)}</div>'
        if "table" in b or ("headers" in b and "rows" in b):
            tbl_obj = b["table"] if isinstance(b.get("table"), dict) else b
            heading = f'<div class="compare-heading">{render_inline(tbl_obj["title"])}</div>' if tbl_obj.get("title") else ""
            return f'<div class="compare-wrap">{heading}{render_table_html(tbl_obj)}</div>'
        if "tabs" in b:
            tb = b["tabs"]
            items = tb.get("items", [])
            check(items, "tabs.items 不能为空。")
            btns = []
            panes = []
            for idx, it in enumerate(items):
                act = " active" if idx == 0 else ""
                btns.append(f'<button type="button" class="tab-btn{act}" onclick="switchTab(this,{idx})">{e(it["label"])}</button>')
                inner = "".join(render_block(sub) for sub in it.get("blocks", []))
                panes.append(f'<div class="tab-pane{act}" data-tab-idx="{idx}"><div class="tab-print-title">{e(it["label"])}</div>{inner}</div>')
            t_title = f'<div class="tabs-title">{render_inline(tb["title"])}</div>' if tb.get("title") else ""
            return (
                '<div class="tabs-block">'
                f'<div class="tabs-head">{t_title}<div class="tabs-nav">{"".join(btns)}</div></div>'
                f'<div class="tabs-body">{"".join(panes)}</div></div>'
            )
        if "switcher" in b:
            sw = b["switcher"]
            items = sw.get("items", [])
            check(items, "switcher.items 不能为空。")
            btns = []
            frames = []
            print_cards = []
            for idx, it in enumerate(items):
                act = " active" if idx == 0 else ""
                btns.append(f'<button type="button" class="sw-btn{act}" onclick="switchState(this,{idx})">{e(it["label"])}</button>')
                img_markup = load_image_markup(it["image"], it.get("alt", it["label"]))
                badge_html = f'<span class="sw-badge">{e(it["badge"])}</span>' if it.get("badge") else ""
                note_html = f'<div class="sw-note">{badge_html}{render_inline(it.get("note", ""))}</div>' if (it.get("note") or it.get("badge")) else ""
                frames.append(f'<div class="sw-frame{act}" data-sw-idx="{idx}">{img_markup}{note_html}</div>')
                if not sw.get("print_image"):
                    img_dup = load_image_markup(it["image"], it.get("alt", it["label"]))
                    print_cards.append(f'<div class="sw-print-item"><div class="panel-title">{e(it["label"])}</div>{img_dup}{note_html}</div>')

            if sw.get("print_image"):
                p_img = load_image_markup(sw["print_image"], sw.get("title", "交互对比图"))
                p_cap = f'<div class="figure-caption">{render_inline(sw["print_caption"])}</div>' if sw.get("print_caption") else ""
                print_html = f'<div class="sw-print">{p_img}{p_cap}</div>'
            else:
                print_html = f'<div class="sw-print"><div class="sw-print-grid">{"".join(print_cards)}</div></div>'

            sw_title = f'<div class="sw-title">{render_inline(sw["title"])}</div>' if sw.get("title") else ""
            sw_hint = f'<span class="sw-hint">{e(sw.get("hint", "网页可点击按钮切换"))}</span>'
            return (
                '<div class="switcher-block">'
                f'<div class="sw-top">{sw_title}<div class="sw-interactive sw-nav">{"".join(btns)}</div>{sw_hint if not sw.get("title") else ""}</div>'
                f'<div class="sw-interactive">{"".join(frames)}</div>'
                f'{print_html}</div>'
            )
        if "code_step" in b:
            cs = b["code_step"]
            chip = f'<span class="step-chip">{e(cs["step_no"])}</span>' if cs.get("step_no") else ""
            goal = f'<p class="step-goal">{render_inline(cs["goal"])}</p>' if cs.get("goal") else ""
            head = f'<div class="step-head"><div class="step-title-row">{chip}<h3 class="step-title">{render_inline(cs["title"])}</h3></div>{goal}</div>'

            file_marks: dict[tuple[str, int], list[int]] = {}
            added_marks: dict[int, list[int]] = {}
            callouts = cs.get("callouts", [])
            for idx, co in enumerate(callouts, 1):
                mark = int(co.get("mark", idx))
                target_file = co.get("file")
                line_val = co.get("line")
                if line_val is not None:
                    line_list = line_val if isinstance(line_val, list) else [line_val]
                    for ln in line_list:
                        if target_file:
                            file_marks.setdefault((target_file, int(ln)), []).append(mark)
                        else:
                            added_marks.setdefault(int(ln), []).append(mark)

            snippets_html = []
            for sn in cs.get("snippets", []):
                if "code" in sn:
                    key, first, last = sn["code"]
                    lines = extract_lines(key, first, last)
                    lang = infer_lang(key, sn.get("lang"))
                    lm = {ln: file_marks[(key, ln)] for ln in range(first, last + 1) if (key, ln) in file_marks}
                    snippets_html.append(render_code_listing(key, lines, first, lang, sn.get("caption"), lm))
                elif "added" in sn:
                    lbl = sn.get("label", "补充代码")
                    lines = sn["added"].splitlines()
                    lang = infer_lang(None, sn.get("lang", "r"))
                    lm = {}
                    for ln in range(1, len(lines) + 1):
                        marks_here = file_marks.get((lbl, ln), []) + added_marks.get(ln, [])
                        if marks_here:
                            lm[("added", ln)] = marks_here
                    snippets_html.append(render_code_listing(lbl, lines, None, lang, sn.get("caption"), lm))
                else:
                    raise ValueError(f"code_step snippet 必须包含 code 或 added: {sn}")

            out_html = render_output_box(cs["output"]) if cs.get("output") else ""

            callout_items_html = ""
            if callouts:
                rows_html = []
                for idx, co in enumerate(callouts, 1):
                    mark = int(co.get("mark", idx))
                    loc = ""
                    if co.get("file") and co.get("line") is not None:
                        ln_str = (
                            ",".join(str(x) for x in co["line"])
                            if isinstance(co["line"], list)
                            else str(co["line"])
                        )
                        loc = f'<span class="explain-loc">L{ln_str}</span>'
                    elif co.get("line") is not None:
                        loc = f'<span class="explain-loc">L{e(co["line"])}</span>'
                    co_title = f'<span class="explain-title">{render_inline(co.get("title", ""))}</span>' if co.get("title") else ""
                    rows_html.append(
                        f'<div class="code-explain-item"><span class="mark-pill">{mark}</span>'
                        f'<div><div class="explain-head">{co_title}{loc}</div>'
                        f'<div class="explain-body">{render_inline(co.get("body", ""))}</div></div></div>'
                    )
                callout_items_html = f'<div class="callout-list">{"".join(rows_html)}</div>'

            io_html = ""
            if cs.get("io"):
                io = cs["io"]
                ins = "、".join(it["name"] if isinstance(it, dict) else str(it) for it in io.get("in", []))
                outs = "、".join(it["name"] if isinstance(it, dict) else str(it) for it in io.get("out", []))
                op = io.get("op", "→")
                io_html = f'<div class="io-strip"><strong>数据流：</strong>{render_inline(ins)} &nbsp;→&nbsp; {render_inline(op)} &nbsp;→&nbsp; {render_inline(outs)}</div>'

            pitfall_html = ""
            if cs.get("pitfall"):
                pitfall_html = f'<div class="step-pitfall"><strong>踩坑提醒：</strong>{render_inline(cs["pitfall"])}</div>'

            return f'<div class="code-step">{head}{"".join(snippets_html)}{out_html}{callout_items_html}{io_html}{pitfall_html}</div>'

        if "code" in b:
            key, first, last = b["code"]
            lines = extract_lines(key, first, last)
            return render_code_listing(key, lines, first, infer_lang(key, b.get("lang")), b.get("caption"))
        if "added" in b:
            return render_code_listing(
                b.get("label", "补充代码"),
                b["added"].splitlines(),
                None,
                infer_lang(None, b.get("lang", "r")),
                b.get("caption"),
            )
        if "figure" in b or "panels" in b:
            fig = b.get("figure", b)
            panels = fig.get("panels", [])
            check(len(panels) in (1, 2), "figure.panels 应包含 1 或 2 个面板。")
            tag_html = f'<span class="figure-tag">{e(fig.get("tag", "图解"))}</span>'
            ftitle_html = f'<span class="figure-title">{render_inline(fig["title"])}</span>' if fig.get("title") else ""
            panels_html = "".join(render_figure_panel(p) for p in panels)
            cap_html = f'<div class="figure-caption">{render_inline(fig["caption"])}</div>' if fig.get("caption") else ""
            notes_html = ""
            if fig.get("notes"):
                lis = "".join(f"<li>{render_inline(n)}</li>" for n in fig["notes"])
                notes_html = f'<ul class="fig-notes">{lis}</ul>'
            rg_html = ""
            if fig.get("read_guide"):
                rg = fig["read_guide"]
                rg_parts = []
                if isinstance(rg, list):
                    for pair in rg:
                        if isinstance(pair, list) and len(pair) == 2 and pair[1]:
                            rg_parts.append(f'<div class="rg-item"><b>{e(pair[0])}：</b>{render_inline(pair[1])}</div>')
                elif isinstance(rg, dict):
                    for k, lbl in (("look", "看哪里"), ("axes", "坐标与色标"), ("takeaway", "结论")):
                        if rg.get(k):
                            rg_parts.append(f'<div class="rg-item"><b>{lbl}：</b>{render_inline(rg[k])}</div>')
                if rg_parts:
                    rg_html = f'<div class="read-guide">{"".join(rg_parts)}</div>'
            return (
                f'<figure class="figure-card"><div class="figure-top">{tag_html}{ftitle_html}</div>'
                f'<div class="figure-panels" style="--cols:{len(panels)}">{panels_html}</div>'
                f'{cap_html}{notes_html}{rg_html}</figure>'
            )
        if "qa" in b:
            items_html = []
            for idx, item in enumerate(b["qa"], 1):
                hint = '<span class="qa-hint">展开参考答案</span>'
                ans_prefix = f'<p><strong>提示：</strong>{render_inline(item["hint"])}</p>' if item.get("hint") else ""
                items_html.append(
                    f'<details class="qa-item"><summary><span class="qa-badge">思考 {idx}</span>'
                    f'<span>{render_inline(item["q"])}</span>{hint}</summary>'
                    f'<div class="qa-answer">{ans_prefix}{render_paragraphs(item["a"])}</div></details>'
                )
            return f'<div class="qa-list">{"".join(items_html)}</div>'

        raise ValueError(f"无法识别的 block 类型: {list(b.keys())}")

    toc_links = []
    sec_htmls = []
    toc_meta = []
    for idx, sec in enumerate(sections, 1):
        sec_id = sec.get("id") or f"sec-{idx}"
        part = sec.get("part", "")
        sec_title = sec["title"]
        toc_title = sec.get("toc_title") or sec_title
        part_line = f'<span class="toc-part">{e(part)}</span>' if part else ""
        active_cls = " active" if idx == 1 else ""
        toc_links.append(f'<li><a class="toc-link{active_cls}" href="#{e(sec_id)}">{part_line}{e(toc_title)}</a></li>')
        toc_meta.append({"id": sec_id, "title": sec_title, "toc_title": toc_title, "part": part})

        blocks_html = "".join(render_block(b) for b in sec.get("blocks", []))
        part_html = f'<div class="section-part">{e(part)}</div>' if part else ""
        lead_html = f'<p class="section-lead">{render_inline(sec["lead"])}</p>' if sec.get("lead") else ""
        pb_cls = " chapter-break" if sec.get("page_break") and idx > 1 else ""
        sec_htmls.append(
            f'<section id="{e(sec_id)}" class="lesson-section{pb_cls}">'
            f'<div class="section-head">{part_html}<h2 class="section-title">{render_inline(sec_title)}</h2>'
            f'{lead_html}</div>{blocks_html}</section>'
        )

    for key, lines in sources.items():
        actual = used[key]
        if coverage == "full":
            expected = list(range(1, len(lines) + 1))
            if actual != expected:
                missing = sorted(set(expected) - set(actual))
                duplicate = sorted(k for k, v in Counter(actual).items() if v > 1)
                raise ValueError(f"{key} 全文模式覆盖不完整：缺行 {missing[:12]}，重复 {duplicate[:12]}")
            print(f"[coverage=full] {key}: {len(lines)} / {len(lines)} lines")
        else:
            if lines and not actual:
                warnings.append(f"{key} 未在讲义中节选任何代码片段")
            print(f"[coverage=selected] {key}: {len(set(actual))} / {len(lines)} unique lines referenced")

    badges_html = ""
    if plan.get("badges"):
        b_spans = [
            f'<span class="badge{" secondary" if i > 0 else ""}">{e(b)}</span>'
            for i, b in enumerate(plan["badges"])
        ]
        badges_html = f'<div class="badge-row">{"".join(b_spans)}</div>'
    sub_html = f'<p class="hero-sub">{render_inline(plan["subtitle"])}</p>' if plan.get("subtitle") else ""
    ov_html = ""
    if plan.get("overview"):
        ov = plan["overview"]
        if isinstance(ov, list):
            ov_title, ov_items = "本篇主线", ov
        else:
            ov_title, ov_items = ov.get("title", "本篇主线"), ov.get("items", [])
        lis = "".join(f"<li>{render_inline(x)}</li>" for x in ov_items)
        ov_html = f'<div class="overview-card"><h2>{render_inline(ov_title)}</h2><ul class="overview-grid">{lis}</ul></div>'

    foot_text = plan.get("foot", title)
    script_js = """
function copyCode(btn){
  var wrap=btn.closest('.code-block-wrap');
  var lines=Array.from(wrap.querySelectorAll('.code-text')).map(function(el){return el.textContent;});
  var txt=lines.join('\\n');
  function done(){var old=btn.textContent;btn.textContent='已复制';setTimeout(function(){btn.textContent=old;},1400);}
  if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(txt).then(done);}
  else{var ta=document.createElement('textarea');ta.value=txt;document.body.appendChild(ta);ta.select();document.execCommand('copy');ta.remove();done();}
}
function switchTab(btn,idx){
  var box=btn.closest('.tabs-block');
  box.querySelectorAll('.tab-btn').forEach(function(b,i){b.classList.toggle('active',i===idx);});
  box.querySelectorAll('.tab-pane').forEach(function(p){p.classList.toggle('active',Number(p.getAttribute('data-tab-idx'))===idx);});
}
function switchState(btn,idx){
  var box=btn.closest('.switcher-block');
  box.querySelectorAll('.sw-btn').forEach(function(b,i){b.classList.toggle('active',i===idx);});
  box.querySelectorAll('.sw-frame').forEach(function(f){f.classList.toggle('active',Number(f.getAttribute('data-sw-idx'))===idx);});
}
window.addEventListener('beforeprint',function(){
  document.querySelectorAll('details.qa-item').forEach(function(d){d.setAttribute('open','');});
});
(function(){
  var links=Array.from(document.querySelectorAll('.sidebar .toc-link'));
  var secs=Array.from(document.querySelectorAll('.lesson-section'));
  if(!('IntersectionObserver' in window)||!links.length) return;
  var obs=new IntersectionObserver(function(entries){
    entries.forEach(function(en){
      if(en.isIntersecting){
        var id=en.target.id;
        links.forEach(function(a){a.classList.toggle('active',a.getAttribute('href')==='#'+id);});
      }
    });
  },{rootMargin:'-18% 0px -70% 0px'});
  secs.forEach(function(s){obs.observe(s);});
})();
"""
    toc_ul = f'<ul class="toc-list">{"".join(toc_links)}</ul>'
    html = (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{e(title)}</title>"
        f"<style>{STYLES.read_text(encoding='utf-8')}</style></head><body>"
        '<div class="shell">'
        f'<aside class="sidebar"><div class="sidebar-brand">{e(title)}<span class="sidebar-sub">目录</span></div>{toc_ul}</aside>'
        '<main class="doc">'
        f'<details class="mobile-toc"><summary>目录（展开）</summary>{toc_ul}</details>'
        f'<header class="hero">{badges_html}<h1>{render_inline(title)}</h1>{sub_html}{ov_html}</header>'
        f'{"".join(sec_htmls)}'
        f'<footer class="doc-foot"><span>{e(foot_text)}</span><span>teach-code-visually</span></footer>'
        "</main></div>"
        f"<script>{script_js}</script></body></html>"
    )
    return html, toc_meta, warnings


def find_browser(preferred: str | None = None) -> Path:
    if preferred:
        p = Path(preferred)
        if p.is_file():
            return p
        raise FileNotFoundError(f"指定的浏览器不存在: {preferred}")
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ]
    for name in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge", "chrome", "msedge"):
        found = shutil.which(name)
        if found:
            candidates.insert(0, found)
    for c in candidates:
        p = Path(c)
        if p.is_file():
            return p
    raise RuntimeError("未找到 Chrome 或 Edge，无法自动导出 PDF。可直接打开 lesson.html 或通过 --browser 指定路径。")


def postprocess_pdf(raw_pdf: Path, out_pdf: Path, toc_meta: list[dict], foot: str, preview_dir: Path | None) -> int:
    try:
        import pymupdf as fitz
    except ImportError:
        try:
            import fitz
        except ImportError:
            shutil.copy2(raw_pdf, out_pdf)
            return -1

    with fitz.open(raw_pdf) as doc:
        n_pages = len(doc)
        font = None
        for font_path in (
            r"C:\Windows\Fonts\msyh.ttc",
            r"C:\Windows\Fonts\simhei.ttf",
            "/System/Library/Fonts/PingFang.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        ):
            fp = Path(font_path)
            if fp.is_file():
                font = fitz.Font(fontfile=str(fp))
                break
        if font is None:
            font = fitz.Font("china-ss")

        page_texts = ["".join(p.get_text().split()) for p in doc]
        toc = []
        cursor = 0
        for item in toc_meta:
            target = "".join(re.sub(r"[`*]", "", item["title"]).split())
            found_idx = cursor
            for pi in range(cursor, n_pages):
                if target and target in page_texts[pi]:
                    found_idx = pi
                    cursor = pi
                    break
            label = f"{item['part']} · {item['toc_title']}" if item.get("part") else item["toc_title"]
            toc.append([1, label, found_idx + 1])

        if toc:
            doc.set_toc(toc)

        ink = (24 / 255, 24 / 255, 27 / 255)
        muted = (113 / 255, 113 / 255, 122 / 255)
        rule = (228 / 255, 228 / 255, 231 / 255)
        for i, page in enumerate(doc, 1):
            r = page.rect
            x0, x1 = 34, r.width - 34
            y_rule = r.height - 27
            y_text = r.height - 14
            page.draw_line((x0, y_rule), (x1, y_rule), color=rule, width=0.7)
            tw = fitz.TextWriter(r)
            if foot:
                tw.append((x0, y_text), foot, font=font, fontsize=8.4)
                tw.write_text(doc[i - 1], color=muted)
            pg_str = f"{i:02d} / {n_pages:02d}"
            pg_w = font.text_length(pg_str, fontsize=8.8)
            tw2 = fitz.TextWriter(r)
            tw2.append((x1 - pg_w, y_text), pg_str, font=font, fontsize=8.8)
            tw2.write_text(doc[i - 1], color=ink)

        doc.subset_fonts()
        doc.save(str(out_pdf), garbage=4, deflate=True)

        if preview_dir is not None:
            if preview_dir.exists():
                shutil.rmtree(preview_dir)
            preview_dir.mkdir(parents=True, exist_ok=True)
            for i, page in enumerate(doc, 1):
                page.get_pixmap(matrix=fitz.Matrix(1.35, 1.35)).save(str(preview_dir / f"page_{i:02d}.png"))
        return n_pages


def export_pdf(
    html_text: str,
    out_pdf: Path,
    toc_meta: list[dict],
    foot: str,
    browser_opt: str | None = None,
    preview_dir: Path | None = None,
) -> int:
    browser = find_browser(browser_opt)
    print_html = html_text.replace('<details class="qa-item">', '<details class="qa-item" open>')
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        html_file = tmp_dir / "print.html"
        raw_pdf = tmp_dir / "raw.pdf"
        profile_dir = tmp_dir / "browser_profile"
        profile_dir.mkdir()
        html_file.write_text(print_html, encoding="utf-8")
        cmd = [
            str(browser),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--no-pdf-header-footer",
            "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=2000",
            f"--user-data-dir={profile_dir}",
            f"--print-to-pdf={raw_pdf}",
            html_file.resolve().as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if not raw_pdf.is_file() or raw_pdf.stat().st_size == 0:
            raise RuntimeError(f"浏览器导出 PDF 失败 (code={res.returncode}): {res.stderr[:400]}")
        return postprocess_pdf(raw_pdf, out_pdf, toc_meta, foot, preview_dir)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plan", type=Path, help="Path to lesson.json")
    ap.add_argument("output", type=Path, help="Output directory")
    ap.add_argument("--pdf", action="store_true", help="Export lesson.pdf via local Chrome/Edge")
    ap.add_argument("--preview", action="store_true", help="Also render preview/page_XX.png (implies --pdf)")
    ap.add_argument("--browser", type=str, default=None, help="Optional Chrome/Edge executable path")
    ap.add_argument("--overwrite", action="store_true", help="Allow writing into a non-empty output directory")
    args = ap.parse_args()

    plan_path = args.plan.resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8-sig"))
    html, toc_meta, warnings = build(plan, plan_path.parent)

    out = args.output.resolve()
    if out.exists() and any(out.iterdir()) and not args.overwrite:
        raise SystemExit("输出目录非空；请使用新目录或传入 --overwrite。")
    out.mkdir(parents=True, exist_ok=True)

    html_path = out / "lesson.html"
    html_path.write_text(html, encoding="utf-8")
    print(f"[OK] {len(toc_meta)} sections -> {html_path}")
    for w in warnings:
        print(f"[WARN] {w}")

    if args.pdf or args.preview:
        pdf_path = out / "lesson.pdf"
        prev_dir = (out / "preview") if args.preview else None
        n_pages = export_pdf(
            html,
            pdf_path,
            toc_meta,
            plan.get("foot", plan["title"]),
            args.browser,
            prev_dir,
        )
        print(f"[OK] {n_pages} pages -> {pdf_path}")
        if prev_dir:
            print(f"[OK] Previews -> {prev_dir}")


if __name__ == "__main__":
    main()
