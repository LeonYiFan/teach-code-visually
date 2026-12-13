"""Initialize an editable lesson or check its handout. Never run any project script."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
from build_lesson import build

ASSETS = Path(__file__).resolve().parents[1] / "assets" / "tutorial"
MODULES = ("toy", "plot", "verify")
DIRS = ("01_source", "02_code", "03_figures", "04_handout", "05_qa")
META = "05_qa/project.json"
PLAN = "04_handout/plan.json"


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def demo_vars(ext):
    if ext == "R":
        return {"EXT": ext, "RUN": "Rscript", "ENV": "基础 R",
                "STRUCTURE": "rbind 将两个基因行放在一起。colnames 把三列命名为 S、T 和 B。colSums 沿每一列向下求和。",
                "QUERY": 'print(total["T"])\nprint(detected["T"])\nprint(keep["T"])',
                "BOUNDARY": "print(total >= 3)\nprint(total > 3)"}
    return {"EXT": ext, "RUN": "python", "ENV": "Python 3.8 或更高版本的标准库",
            "STRUCTURE": "字典 umi 的键是捕获点名，值依次为 G1 和 G2 的计数。items() 每次取出一个点名 k 及其对应的一组数字 v。",
            "QUERY": 'print(total["T"], detected["T"], keep["T"])',
            "BOUNDARY": "print([k for k, n in total.items() if n >= 3])\nprint([k for k, n in total.items() if n > 3])"}


def companion(module, ext):
    goal, params = {
        "toy": ("构造小数据，返回可与手算对照的对象", ""),
        "plot": ("读取演示对象或真实对象，标明来源和单位，将配图写入 03_figures", "obj, out_dir"),
        "verify": ("对照已知值核验维度、关键数字和一个边界条件", "obj"),
    }[module]
    msg = "⟦"+goal+"⟧"
    if ext == "R":
        return f'lesson_{module} <- function({params}) {{\n  stop("{msg}")\n}}\n'
    return f'def lesson_{module}({params}):\n    raise NotImplementedError("{msg}")\n'


def draft_blocks(idx, spec, ext):
    """Leave cues only. Never carry values from the example into a new dataset."""
    lead = {"p": "⟦"+spec["prompt"]+"⟧"}
    if idx == 1:
        return [lead, {"note": "本课目标", "text": "⟦选定一个贯穿对象和一个对照⟧"}]
    if idx == 2:
        return [lead, {"tag": "输入清单", "panels": [{"title": "从哪里开始",
                 "table": [["文件或对象", "形状与单位", "用途"], ["⟦对象⟧", "⟦行列⟧", "⟦用途⟧"]]}],
                 "caption": "⟦指明来源和可独立运行的范围⟧"}]
    if idx == 3:
        return [lead, {"tag": "教学模拟", "panels": [
                {"title": "操作前", "table": [["对象", "⟦变量⟧"], ["⟦对象⟧", "⟦输入⟧"]], "mark":[[1,1]]},
                {"title": "操作后", "table": [["对象", "⟦指标⟧"], ["⟦对象⟧", "⟦结果⟧"]], "mark":[[1,1]]}],
                "caption": "⟦优先用本课数据按示意图样例绘图，替换为单个 image 面板。确需逐格查询时可保留两表。写出具体算式⟧", "export": "fig-trace"}]
    if idx == 4:
        return [lead, {"h": "⟦为什么需要这个参数？⟧"}, {"p": "⟦用贯穿对象逐步解释⟧"},
                {"note": "输出交给哪一步", "text": "⟦输出名称、结构和用途⟧"}]
    if idx == 5:
        return [lead, {"added":"⟦检查对象的语句⟧", "label":"读取结果"},
                {"p":"⟦期望值、观测值和偏差原因⟧"}]
    if idx == 6:
        return [lead, {"tag": "⟦原脚本或补充分析 · 数据性质⟧", "panels": [
                {"title":"⟦图 1 的问题⟧", "table":[["⟦把 table 字段替换为 image 和实际相对路径⟧"]]}],
                "caption":"⟦图例、单位、观察、证据边界⟧", "export":"fig-result"},
                {"p":"⟦指出原始行号或 plot."+ext+" 中的绘图入口⟧"}]
    if idx == 7:
        return [lead, {"note":"反例", "text":"⟦只改一项，解释变与不变⟧"}]
    return [lead, {"added":"⟦实际执行命令，注明运行目录⟧", "label":"从新会话开始"},
            {"h":"⟦先做一道预测题⟧"}, {"note":"参考答案","text":"⟦推导、如何检查、运行限制⟧"}]


def chapter_pages(lesson, lengths, demo, ext):
    chapter = load(ASSETS / "chapters.json")
    pages = lesson["pages"]
    if demo:
        for key, value in demo_vars(ext).items():
            for item in chapter:
                for b in item["demo"]:
                    for attr, text in b.items():
                        if isinstance(text, str):
                            b[attr] = text.replace(f"@{key}@", value)
    for idx, spec in enumerate(chapter, 1):
        common = {"part": spec["part"], "title": spec["title"]}
        blocks = spec["demo"] if demo else draft_blocks(idx, spec, ext)
        lead = "⟦写一句本节阅读提示⟧"
        if demo:
            lead = [
                "同一列数据可以回答两个问题。先分清分子总量与基因种类，再看筛选规则。",
                "每个点是一组观测。不要沿着基因行把不同位置的数据加到一起。",
                "同一列数字，先直接求和，再转成 0 和 1 求和。",
                "在原代码中依次找到输入、求和、非零计数和条件筛选。",
                "学会在同一个会话里查看变量，再与第 3 章的手算对照。",
                "对比同一批点的两个指标，检查高值是否集中在同一个点。",
                "本次只改动一个比较符号，其他条件保持原样。",
                "先独立作答，再打开练习脚本，最后核对答案。",
            ][idx-1]
        if idx == 4:
            for name, count in lengths.items():
                for first in range(1, count+1, 12):
                    last = min(count, first+11)
                    headline = spec["title"] if demo else f"⟦为 {name} 第 {first}–{last} 行写学习问题⟧"
                    pages.append(dict(common, title=headline, lead=lead,
                                      blocks=[{"code": [name, first, last]}]+blocks))
        else:
            pages.append(dict(common, lead=lead, blocks=blocks))
    index = [["章节", "页码", "学习任务"]]
    for spec in chapter:
        ns = [i for i, p in enumerate(pages, 1) if p["part"] == spec["part"]]
        index.append([spec["part"].split()[0], str(ns[0]) if len(ns)==1 else f"{ns[0]}–{ns[-1]}", spec["title"]])
    pages[0]["blocks"].insert(1, {"tag": "阅读目录", "panels": [{"title": "按问题查找章节", "table": index}],
                                 "caption": "先读问题，选一项亲手验证，再看它如何进入下一个步骤。"})


def visual_demo(plan, out):
    """Use the same tiny counts for the diagrams, code exercise and result plot."""
    try:
        from illustrate import render
    except ImportError:
        print("缺少 PyMuPDF，示范课保留可读的前后对照表。绘制讲义插图需要 PyMuPDF。")
        return
    diagrams=load(ASSETS.parent/"diagram-examples.json")[:2]
    folder=out/"03_figures"
    render(diagrams,folder)
    save(folder/"schematics.json",diagrams)
    inputs,trace=plan["pages"][1:3]
    inputs["blocks"][0]["p"]=inputs["blocks"][0]["p"].replace("每格是该基因在该点的 UMI 数。","先比较 S 和 T。第三个点 B 只有 1 个来自 G2 的 UMI。")
    for page,frame,caption,alt in (
        (inputs,diagrams[0],"T 点的 G1 计数为 0，表示本例中没有检出 G1。单凭这个 0 无法断言 G1 完全没有表达。","S 有 2 个 G1 和 1 个 G2 计数。T 的 3 个计数都来自 G2。"),
        (trace,diagrams[1],"每行代表一个基因，每列代表一个捕获点。沿 T 列往下看，G2 的 3 个 UMI 在右表只记一次。","T 列由 0、3 变为 0、1。列和由 3 变为 1。")
    ):
        block=page["blocks"][1]
        block.update(tag="补充图解  /  03_figures / schematics.json",caption=caption,
                     panels=[{"title":"","image":"../03_figures/"+frame["name"]+".png","alt":alt}])


def create(args):
    out = args.root.resolve()
    require(not out.exists(), "请选择尚不存在的项目目录，现有内容不会被覆盖。")
    if args.demo:
        ext = "R" if args.demo == "r" else "py"
        inputs = [ASSETS/"examples"/("spot_counts."+ext)]
    else:
        inputs = args.source
        ext = {"r": "R", "python": "py"}.get(args.language)
        if not ext:
            kinds = {p.suffix.lower() for p in inputs}
            require(kinds in ({".r"}, {".py"}), "混合语言或其他文本脚本请用 --language r 或 python 指定配套语言。")
            ext = "R" if ".r" in kinds else "py"
    lengths = {}
    has_text = False
    for path in inputs:
        require(path.name.casefold() not in {n.casefold() for n in lengths}, f"源文件同名，请先区分 {path.name}")
        content = path.read_text(encoding="utf-8-sig")
        require("\0" not in content and path.suffix.lower() != ".ipynb",
                "请输入 UTF-8 文本脚本。Notebook 请先按单元格导出代码并保留原文件。")
        lengths[path.name] = len(content.splitlines())
        has_text |= bool(content.strip())
    require(has_text, "整组源文件均为空，没有可讲解的代码。")
    title = args.title or ("同样的 UMI 总数，不同的基因数" if args.demo else inputs[0].stem+" 图解课")
    foot = "教学模拟  /  "+("R" if ext == "R" else "Python")+" 练习  ·  所有数值均为示例" if args.demo else "⟦标明本页数据来源和执行状态⟧"
    plan = {"title": title, "foot": foot, "sources": {n: "../01_source/"+n for n in lengths}, "pages": []}
    chapter_pages(plan, lengths, args.demo, ext)
    for name, count in lengths.items():
        if count == 0:
            plan["pages"][0]["blocks"].append({"p":f"{name} 为空文件，已保留原件，无代码行或输出。"})
    out.mkdir(parents=True, exist_ok=False)
    for folder in DIRS:
        (out/folder).mkdir()
    originals = {}
    for path in inputs:
        hash0 = digest(path)
        dest = out/"01_source"/path.name
        shutil.copyfile(path, dest)
        require(digest(dest) == hash0, "源文件复制后校验失败")
        originals[path.name] = hash0
    files = []
    for module in MODULES:
        name = module+"."+ext
        dest = out/"02_code"/name
        files.append(name)
        if args.demo:
            shutil.copyfile(ASSETS/"examples"/name, dest)
        else:
            dest.write_text(companion(module, ext), encoding="utf-8")
    if args.demo:
        shutil.copyfile(ASSETS/"examples"/"fig-01.svg", out/"03_figures"/"fig-01.svg")
        visual_demo(plan, out)
    save(out/PLAN, plan)
    save(out/META, {"sha256": originals, "companions": files, "example": args.demo})
    shutil.copyfile(ASSETS/"checklist.md", out/"05_qa"/"checklist.md")
    print("示范课已创建。" if args.demo else "已创建草稿。请按语义调整切段，替换 ⟦…⟧ 并编写配套代码。")
    print(out/PLAN)


def verify_originals(fitz, page, planned, base):
    """Verify source pixels in the PDF, not visual registration or monitor ICC behavior."""
    paths = [base / panel["image"] for block in planned["blocks"]
             for panel in block.get("panels", []) if panel.get("role") == "source"]
    if not paths:
        return
    require(page.rotation == 0, f"第 {page.number+1} 页被旋转，请检查底图方向。")
    # Compare the embedded raster and placement. Check occlusion separately in the page proof.
    shown = page.get_image_info(hashes=True)
    for path in paths:
        original = fitz.Pixmap(str(path))
        require(not original.alpha and original.n in (1, 3),
                f"原图像素核验仅支持无透明通道的灰度或 RGB。{path.name}")
        for idx, info in enumerate(shown):
            if (info["width"], info["height"], info["digest"]) != (
                    original.width, original.height, original.digest):
                continue
            a, b, c, d, _, _ = info["transform"]
            if (a>0 and d>0 and abs(b)+abs(c)<.01 and
                    abs((a/d)/(original.width/original.height)-1)<.001 and
                    (page.rect + (-.1,-.1,.1,.1)).contains(fitz.Rect(info["bbox"]))):
                shown.pop(idx)
                break
        else:
            raise ValueError(f"第 {page.number+1} 页原图像素、方向或比例不符。{path.name}")


def audit(args):
    root = args.root.resolve()
    manifest, plan = load(root/META), load(root/PLAN)
    require(all((root/f).is_dir() for f in DIRS), "缺少项目目录。")
    require(set(manifest["sha256"]) == set(plan["sources"]), "原始文件清单与讲义不一致。")
    for name, sha in manifest["sha256"].items():
        path = root/"01_source"/name
        require((root/PLAN).parent.joinpath(plan["sources"][name]).resolve() == path.resolve(), "原代码路径与项目不一致。")
        require(digest(path)==sha, f"原始副本有变动 {name}")
    checktext = (root/"05_qa"/"checklist.md").read_text(encoding="utf-8-sig")
    require("- [ ]" in checktext or "- [x]" in checktext.lower(), "质量清单为空。")
    for name in manifest["companions"]:
        code = (root/"02_code"/name).read_text(encoding="utf-8-sig")
        require(code.strip() and "⟦" not in code, f"请完成配套文件 {name}")
    require("⟦" not in json.dumps(plan, ensure_ascii=False), "讲义仍有未填写的模板标记。")
    html, _ = build(plan, (root/PLAN).parent)
    if args.rendered:
        folder = root/args.rendered
        require((folder/"lesson.html").read_text(encoding="utf-8")==html, "排版输出与当前计划不一致，请重新生成。")
        pdf = folder/"lesson.pdf"
        require(pdf.read_bytes()[:5] == b"%PDF-", "PDF 文件头不正确。")
        try:
            import pymupdf as fitz
        except ImportError:
            import fitz
        with fitz.open(pdf) as doc:
            require(len(doc)==len(plan["pages"]), "PDF 页数与计划不一致。")
            for page, planned in zip(doc, plan["pages"]):
                data = "".join(page.get_text().split())
                require("".join(planned["title"].split()) in data, f"第 {page.number+1} 页标题不符。")
                verify_originals(fitz, page, planned, (root/PLAN).parent)
                for b in planned["blocks"]:
                    if "export" in b:
                        png = folder/(b["export"]+".png")
                        require(png.is_file() and png.stat().st_size>0, f"导出图缺失 {png.name}")
        print("已对照排版内容、PDF 页数与标题、导出图文件。")
    print("项目结构检查通过。未运行分析代码，未代替科学判断与逐页目检。")
    print(f'检查单中未勾选 {checktext.count("- [ ]")} 项，请在 05_qa/checklist.md 记录实际结果。')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    subs = ap.add_subparsers(dest="command", required=True)
    new = subs.add_parser("new")
    new.add_argument("root", type=Path)
    choice = new.add_mutually_exclusive_group(required=True)
    choice.add_argument("--source", action="append", type=Path, help="repeat for multiple files")
    choice.add_argument("--demo", choices=["r", "python"])
    new.add_argument("--title")
    new.add_argument("--language", choices=["r", "python"])
    check = subs.add_parser("check")
    check.add_argument("root", type=Path)
    check.add_argument("--rendered", type=Path, help="output folder relative to project root or absolute")
    args = ap.parse_args()
    try:
        (create if args.command == "new" else audit)(args)
    except (ValueError, KeyError, OSError) as error:
        sys.exit(f"项目检查未完成。{error}")


if __name__ == "__main__":
    main()
