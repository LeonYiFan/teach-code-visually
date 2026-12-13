"""Offline regression checks. Every image is synthetic, generated in a fresh folder."""
import copy
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_lesson import build, check_source_png
from illustrate import pdf, render
from print_lesson import render as print_lesson
from tutorial_project import verify_originals


def png(path, depth=8, kind=2, rgb=b"\xe3\xa4\xcf"):
    def chunk(code, body):
        return struct.pack(">I", len(body)) + code + body + struct.pack(">I", zlib.crc32(code+body))
    meta = struct.pack(">IIBBBBB", 360, 240, depth, kind, 0, 0, 0)
    px = rgb if kind==2 else b"\x20"*(depth//8)
    data = zlib.compress((b"\x00"+px*360)*240)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",meta)+chunk(b"IDAT",data)+chunk(b"IEND",b""))


class ImageChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.img = self.base/"example.png"
        png(self.img)
        self.spec = dict(name="pair", type="registered", image=self.img.name,
                         image_size=[360,240], scale=.3, points={"S":[300,200],"T":[900,700]},
                         focus="S", title="定位演示", tag="教学模拟", guide="保持原色。")
        panel = dict(title="标本", role="source", image=self.img.name)
        block = dict(panels=[panel],tag="教学模拟",caption="合成底图。")
        self.page = dict(title="核对图像",lead="请比较。",blocks=[block])

    def test_registered(self):
        render([self.spec], self.base, booklet=True, base=self.base)
        with pdf.open(self.base/"diagrams.pdf") as doc:
            info = doc[0].get_image_info(hashes=True)
            self.assertEqual([i["digest"] for i in info], [pdf.Pixmap(str(self.img)).digest]*2)
            box = pdf.Rect(info[1]["bbox"])
            centers = [d["rect"].tl+(d["rect"].br-d["rect"].tl)*.5 for d in doc[0].get_drawings()
                       if d["color"] and abs(d["rect"].width-24)<.01]
            for x,y in self.spec["points"].values():
                pt = pdf.Point(box.x0+box.width*(x*.3/360), box.y0+box.height*(y*.3/240))
                self.assertTrue(any(abs(c-pt)<.02 for c in centers))

    def test_reject_misleading_inputs(self):
        for bad in [dict(image_size=[240,360]),dict(points={"S":[1200,10]}),dict(scale=0),
                    dict(points={"S":[2,2],"T":[3,3]}),dict(image="not-there.png")]:
            spec = copy.deepcopy(self.spec)
            spec.update(bad)
            with self.assertRaises(ValueError):
                render([spec],self.base,base=self.base)
        png(self.img,16,0)
        with self.assertRaises(ValueError):
            check_source_png(self.img)
        self.img.write_bytes(b"not a PNG")
        with self.assertRaises(ValueError):
            check_source_png(self.img)

    def test_pdf_source(self):
        for kind in (0,2):
            png(self.img,8,kind)
            plan = dict(title="图解",pages=[self.page])
            html, sources = build(plan,self.base)
            self.assertIn("原色底图",html)
            print_lesson(plan,sources,self.base,self.base,False)
            with pdf.open(self.base/"lesson.pdf") as doc:
                page=doc[0]
                verify_originals(pdf,page,self.page,self.base)
                page.set_rotation(180)
                with self.assertRaises(ValueError):
                    verify_originals(pdf,page,self.page,self.base)
                page.set_rotation(0)
                png(self.img,rgb=b"\x21\x99\xa8")
                with self.assertRaises(ValueError):
                    verify_originals(pdf,page,self.page,self.base)


if __name__ == "__main__":
    unittest.main()
