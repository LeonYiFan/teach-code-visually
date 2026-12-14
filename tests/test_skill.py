"""Unit and integration checks for the refactored teach-code-visually skill."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from build_lesson import build, export_pdf, render_inline  # noqa: E402
from illustrate import pdf as fitz_mod, render as render_illustrate  # noqa: E402


def make_png(path: Path) -> None:
    def chunk(code: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + code + body + struct.pack(">I", zlib.crc32(code + body))

    meta = struct.pack(">IIBBBBB", 360, 240, 8, 2, 0, 0, 0)
    data = zlib.compress((b"\x00" + b"\xe3\xa4\xcf" * 360) * 240)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", meta) + chunk(b"IDAT", data) + chunk(b"IEND", b""))


SVG_TEMPLATE = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 120">
  <defs>
    <marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
      <path d="M0,0 L6,3 L0,6 Z" fill="#0d7c74"/>
    </marker>
  </defs>
  <rect x="10" y="20" width="120" height="60" rx="8" fill="#eff6ff" stroke="#2563eb"/>
  <line x1="130" y1="50" x2="250" y2="50" stroke="#0d7c74" stroke-width="2" marker-end="url(#arrow)"/>
  <text x="70" y="55" font-size="14" text-anchor="middle" fill="#0f2942">{label}</text>
</svg>"""


class SkillCoreTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        (self.base / "demo.R").write_text(
            "library(Seurat)\n"
            "counts <- Read10X_h5('m.h5')\n"
            "seu <- CreateSeuratObject(counts)\n"
            "seu$nCount_RNA\n",
            encoding="utf-8",
        )
        (self.base / "fig1.svg").write_text(SVG_TEMPLATE.format(label="输入矩阵"), encoding="utf-8")
        (self.base / "fig2.svg").write_text(SVG_TEMPLATE.format(label="输出对象"), encoding="utf-8")

    def test_inline_markdown_safety(self) -> None:
        html = render_inline("注意 **<script>** 与 **`nCount_RNA`** 以及 `a*b` 以及 [文档](https://example.com)")
        self.assertIn("<strong>&lt;script&gt;</strong>", html)
        self.assertIn('<strong><code class="inline-code">nCount_RNA</code></strong>', html)
        self.assertIn('<code class="inline-code">a*b</code>', html)
        self.assertIn('href="https://example.com"', html)

    def test_dict_table_block(self) -> None:
        plan = {
            "title": "表格测试",
            "sections": [
                {
                    "title": "表格节",
                    "blocks": [
                        {
                            "table": {
                                "title": "排查表",
                                "headers": ["现象", "修复"],
                                "rows": [["报错", "加上 **`sf_use_s2(FALSE)`**"]],
                            }
                        }
                    ],
                }
            ],
        }
        html, _, _ = build(plan, self.base)
        self.assertIn("排查表", html)
        self.assertIn('<strong><code class="inline-code">sf_use_s2(FALSE)</code></strong>', html)

    def test_rich_sections_and_svg_namespace_isolation(self) -> None:
        plan = {
            "title": "空间测试课",
            "subtitle": "新手测试讲义",
            "badges": ["R", "Seurat"],
            "overview": {"title": "掌握重点", "items": ["看懂 `CreateSeuratObject`", "分辨 SVG 隔离"]},
            "sources": {"demo.R": "demo.R"},
            "coverage": "selected",
            "sections": [
                {
                    "id": "concept",
                    "part": "模块 1",
                    "title": "概念对比",
                    "lead": "先对比两种模式。",
                    "blocks": [
                        {"callout": "analogy", "title": "类比", "body": "像 **成绩单** 一样理解矩阵。"},
                        {
                            "compare": {
                                "title": "对比表",
                                "headers": ["指标", "旧版", "新版"],
                                "highlight_cols": [2],
                                "rows": [["清晰度", "固定字号", "**矢量 SVG**"]],
                            }
                        },
                        {
                            "figure": {
                                "tag": "原理图",
                                "panels": [
                                    {"title": "图一", "image": "fig1.svg"},
                                    {"title": "图二", "image": "fig2.svg"},
                                ],
                                "read_guide": {"look": "看箭头", "axes": "无坐标", "takeaway": "ID 自动隔离"},
                            }
                        },
                    ],
                },
                {
                    "id": "code",
                    "part": "模块 2",
                    "title": "核心代码",
                    "page_break": True,
                    "blocks": [
                        {
                            "code_step": {
                                "step_no": "Step 2.1",
                                "title": "读入并建对象",
                                "goal": "构建 `Seurat` 对象。",
                                "snippets": [{"code": ["demo.R", 2, 3], "caption": "主干语句"}],
                                "callouts": [
                                    {"mark": 1, "file": "demo.R", "line": 2, "title": "Read10X_h5", "body": "读 H5 矩阵"},
                                    {"mark": 2, "file": "demo.R", "line": 3, "title": "CreateSeuratObject", "body": "包装对象"},
                                ],
                                "io": {
                                    "in": [{"name": "m.h5", "shape": "基因 × 点", "desc": "稀疏矩阵"}],
                                    "op": "包装对象",
                                    "out": [{"name": "seu", "shape": "Seurat", "desc": "含 `nCount_RNA`"}],
                                },
                                "pitfall": "不要覆盖变量。",
                            }
                        },
                        {"qa": [{"q": "为什么会报错？", "hint": "看括号", "a": "行号越界。"}]},
                    ],
                },
            ],
        }
        html, toc_meta, warnings = build(plan, self.base)
        self.assertEqual(len(toc_meta), 2)
        self.assertEqual(warnings, [])
        # SVG IDs must be isolated per inline SVG
        self.assertIn('id="s1_arrow"', html)
        self.assertIn('url(#s1_arrow)', html)
        self.assertIn('id="s2_arrow"', html)
        self.assertIn('url(#s2_arrow)', html)
        # Code step markers, syntax highlight & IO snapshot
        self.assertIn('<span class="mark-pill">1</span>', html)
        self.assertIn("tok-fn", html)
        self.assertIn("io-flow", html)
        self.assertIn("chapter-break", html)

    def test_coverage_modes_and_svg_validation(self) -> None:
        bad_svg = self.base / "bad.svg"
        bad_svg.write_text("<svg><rect width='10' height='10'/></svg>", encoding="utf-8")
        plan_bad_svg = {
            "title": "校验",
            "sections": [{"title": "图", "blocks": [{"figure": {"panels": [{"image": "bad.svg"}]}}]}],
        }
        with self.assertRaises(ValueError):
            build(plan_bad_svg, self.base)

        plan_full = {
            "title": "全文",
            "sources": {"demo.R": "demo.R"},
            "coverage": "full",
            "sections": [{"title": "S1", "blocks": [{"code": ["demo.R", 1, 2]}]}],
        }
        with self.assertRaises(ValueError):
            build(plan_full, self.base)

        plan_oob = {
            "title": "越界",
            "sources": {"demo.R": "demo.R"},
            "sections": [{"title": "S1", "blocks": [{"code": ["demo.R", 1, 9]}]}],
        }
        with self.assertRaises(ValueError):
            build(plan_oob, self.base)

    def test_legacy_pages_and_illustrate_regression(self) -> None:
        img = self.base / "ex.png"
        make_png(img)
        spec = {
            "name": "pair",
            "type": "registered",
            "image": img.name,
            "image_size": [360, 240],
            "scale": 0.3,
            "points": {"S": [300, 200], "T": [900, 700]},
            "focus": "S",
            "title": "定位演示",
            "tag": "原理示意",
            "guide": "对照圆环位置。",
        }
        targets = render_illustrate([spec], self.base, booklet=False, base=self.base)
        self.assertTrue(targets[0].is_file())

        legacy_plan = {
            "title": "旧版兼容",
            "sources": {"demo.R": "demo.R"},
            "pages": [
                {
                    "part": "01",
                    "title": "页一",
                    "lead": "引导",
                    "blocks": [{"code": ["demo.R", 1, 4]}, {"note": "提示", "text": "旧版 note"}],
                }
            ],
        }
        html, _, _ = build(legacy_plan, self.base)
        self.assertIn("旧版 note", html)

    def test_pdf_export_and_preview_generation(self) -> None:
        plan = {
            "title": "PDF 导出验收",
            "foot": "测试页脚",
            "sources": {"demo.R": "demo.R"},
            "sections": [
                {
                    "part": "P1",
                    "title": "导出测试章节",
                    "blocks": [
                        {"figure": {"tag": "SVG", "panels": [{"title": "示意", "image": "fig1.svg"}]}},
                        {"qa": [{"q": "问题一", "a": "PDF 中会自动展开此答案。"}]},
                    ],
                }
            ],
        }
        html, toc_meta, _ = build(plan, self.base)
        out_dir = self.base / "out"
        out_dir.mkdir()
        pdf_path = out_dir / "lesson.pdf"
        prev_dir = out_dir / "preview"
        n_pages = export_pdf(html, pdf_path, toc_meta, "测试页脚", preview_dir=prev_dir)
        self.assertGreaterEqual(n_pages, 1)
        self.assertTrue(pdf_path.is_file() and pdf_path.stat().st_size > 1000)
        self.assertTrue((prev_dir / "page_01.png").is_file())
        with fitz_mod.open(pdf_path) as doc:
            text = doc[0].get_text()
            self.assertIn("自动展开此答案", text)
            self.assertIn("01/01", "".join(text.split()))
            self.assertTrue(doc.get_toc())


if __name__ == "__main__":
    unittest.main()
