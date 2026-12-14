"""Unit and integration checks for teach-code-visually v3."""
from pathlib import Path
import struct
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
      <path d="M0,0 L6,3 L0,6 Z" fill="#0f766e"/>
    </marker>
  </defs>
  <rect x="10" y="20" width="120" height="60" rx="8" fill="#f0fdfa" stroke="#0f766e"/>
  <line x1="130" y1="50" x2="250" y2="50" stroke="#0f766e" stroke-width="2" marker-end="url(#arrow)"/>
  <text x="70" y="55" font-size="14" text-anchor="middle" fill="#18181b">{label}</text>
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
        (self.base / "fig_print.svg").write_text(SVG_TEMPLATE.format(label="打印合图"), encoding="utf-8")

    def test_inline_markdown_safety(self) -> None:
        html = render_inline("注意 **<script>** 与 **`nCount_RNA`** 以及 `a*b` 以及 [文档](https://example.com)")
        self.assertIn("<strong>&lt;script&gt;</strong>", html)
        self.assertIn('<strong><code class="inline-code">nCount_RNA</code></strong>', html)
        self.assertIn('<code class="inline-code">a*b</code>', html)
        self.assertIn('href="https://example.com"', html)

    def test_v3_blocks_tabs_switcher_output_and_notes(self) -> None:
        plan = {
            "title": "v3 特性验证课",
            "subtitle": "极简出版风格测试",
            "badges": ["R", "Seurat"],
            "overview": {"title": "主线", "items": ["看懂 `CreateSeuratObject`"]},
            "sources": {"demo.R": "demo.R"},
            "coverage": "selected",
            "sections": [
                {
                    "id": "concept",
                    "part": "模块 1",
                    "title": "交互与图表",
                    "lead": "测试 tabs 与 switcher。",
                    "blocks": [
                        {
                            "switcher": {
                                "title": "交互状态切换",
                                "items": [
                                    {"label": "状态 A", "badge": "A", "image": "fig1.svg", "note": "说明 A"},
                                    {"label": "状态 B", "badge": "B", "image": "fig2.svg", "note": "说明 B"},
                                ],
                                "print_image": "fig_print.svg",
                                "print_caption": "打印静态对照",
                            }
                        },
                        {
                            "figure": {
                                "tag": "示意",
                                "panels": [{"title": "单面板", "image": "fig1.svg"}],
                                "notes": ["第一句弹性读图提示", "第二句带 **`code`** 提示"],
                            }
                        },
                    ],
                },
                {
                    "id": "code",
                    "part": "模块 2",
                    "title": "微步代码与输出快照",
                    "page_break": True,
                    "blocks": [
                        {
                            "tabs": {
                                "title": "方式切换",
                                "items": [
                                    {
                                        "label": "方案一",
                                        "blocks": [
                                            {"code": ["demo.R", 2, 2]},
                                            {"output": {"label": "dim(counts)", "text": "[1] 33538  3813"}},
                                        ],
                                    },
                                    {
                                        "label": "方案二",
                                        "blocks": [{"code": ["demo.R", 3, 3]}],
                                    },
                                ],
                            }
                        },
                        {
                            "code_step": {
                                "step_no": "2.1",
                                "title": "读入并建对象",
                                "goal": "构建 `Seurat` 对象。",
                                "snippets": [{"code": ["demo.R", 2, 3]}],
                                "output": {"label": "seu 输出", "text": "An object of class Seurat"},
                                "callouts": [
                                    {"mark": 1, "file": "demo.R", "line": 2, "title": "Read10X_h5", "body": "读 H5"},
                                    {"mark": 2, "file": "demo.R", "line": 3, "title": "CreateSeuratObject", "body": "建对象"},
                                ],
                                "pitfall": "不要覆盖变量。",
                            }
                        },
                        {
                            "table": {
                                "title": "排查表",
                                "headers": ["现象", "修复"],
                                "rows": [["报错", "加上 **`sf_use_s2(FALSE)`**"]],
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
        # SVG namespace isolation across 3 SVGs (fig1, fig2, fig_print)
        self.assertIn('id="s1_arrow"', html)
        self.assertIn('id="s2_arrow"', html)
        self.assertIn('id="s3_arrow"', html)
        self.assertIn('id="s4_arrow"', html)
        # V3 structures present
        self.assertIn("switchTab(", html)
        self.assertIn("switchState(", html)
        self.assertIn("output-block", html)
        self.assertIn("33538  3813", html)
        self.assertIn("An object of class Seurat", html)
        self.assertIn("fig-notes", html)
        self.assertIn("sw-print", html)
        self.assertIn('<strong><code class="inline-code">sf_use_s2(FALSE)</code></strong>', html)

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

    def test_pdf_export_tabs_switcher_and_preview(self) -> None:
        plan = {
            "title": "PDF v3 导出验收",
            "foot": "测试页脚",
            "sources": {"demo.R": "demo.R"},
            "sections": [
                {
                    "part": "P1",
                    "title": "导出测试章节",
                    "blocks": [
                        {
                            "tabs": {
                                "title": "对比",
                                "items": [
                                    {"label": "分支甲", "blocks": [{"output": "alpha_out"}]},
                                    {"label": "分支乙", "blocks": [{"output": "beta_out"}]},
                                ],
                            }
                        },
                        {
                            "switcher": {
                                "title": "状态切换",
                                "items": [{"label": "一", "image": "fig1.svg", "note": "帧一"}],
                                "print_image": "fig_print.svg",
                                "print_caption": "合并对照",
                            }
                        },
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
            self.assertIn("alpha_out", text)
            self.assertIn("beta_out", text)
            self.assertIn("打印合图", text)
            self.assertIn("自动展开此答案", text)
            self.assertIn("01/01", "".join(text.split()))
            self.assertTrue(doc.get_toc())


if __name__ == "__main__":
    unittest.main()
