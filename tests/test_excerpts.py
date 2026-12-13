"""Check both coverage modes on a file with an interior blank line."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_lesson import build
from print_lesson import render, pdf


class CoverageChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        (self.base/"a.R").write_text("n <- 3\n\nprint(n)\n",encoding="utf-8")
        self.page = dict(title="练习",lead="取出首尾两行。")
        self.plan = dict(title="代码",pages=[self.page],sources={"a.R":"a.R"})

    def lesson(self, spans):
        self.page["blocks"]=[dict(code=["a.R",a,z]) for a,z in spans]
        return build(self.plan, self.base)

    def test_keeps_real_line_numbers(self):
        self.plan["coverage"]="selected"
        html, src = self.lesson([(1,1),(3,3)])
        self.assertIn("<i>3</i>",html)
        render(self.plan,src,self.base,self.base,False)
        with pdf.open(self.base/"lesson.pdf") as doc:
            text="".join(doc[0].get_text().split())
            self.assertIn("原代码节选",text)
            self.assertIn("第3–3行",text)

    def test_both_modes(self):
        self.lesson([(1,3)])
        with self.assertRaises(ValueError):
            self.lesson([(1,1),(3,3)])
        self.plan["coverage"]="selected"
        for bad in [[], [(0,1)], [(1,4)], [(1,2),(2,3)], [(3,3),(1,1)]]:
            with self.assertRaises(ValueError):
                self.lesson(bad)


if __name__ == "__main__":
    unittest.main()
