# 科研代码图解课 · teach-code-visually

把科研分析脚本做成**像资深师兄在旁带读**的中文图文讲义：**Distill 极简出版风格 HTML + 同步自然分页 A4 PDF**。

## 特点

- **真人讲师口吻，拒绝 AI 腔**：主次分明，直接点出哪些代码扫过即可、哪一行最易把结果跑反，补全分析流程定位与生物学选型背景。
- **弹性微步流 + 数据输出快照**：每次聚焦 3–12 行核心源码，紧贴自然解读与 `output` 控制台前几行真实长相，彻底解决“代码在上一页、解释在下一页”和“靠脑补数据结构”的痛点。
- **去文字化的矢量 SVG 图解**：注重画实际组织覆盖、坐标变换与数据流动，少用大盒子堆纯文字。
- **高价值轻量 HTML 交互**：内置 `tabs`（跨版本/平台代码对比切换）与 `switcher`（分辨率/参数踩坑交互演示）；导出 PDF 时自动优雅平铺与合成对比图。

## 快速运行

```sh
# 仅生成自包含 HTML（零第三方依赖）
python scripts/build_lesson.py path/to/lesson.json path/to/output --overwrite

# 生成 HTML + 本机 Chrome/Edge 自动导出 PDF + 输出逐页 PNG 预览
python scripts/build_lesson.py path/to/lesson.json path/to/output --pdf --preview --overwrite
```

## 文档入口

| 内容 | 位置 |
| --- | --- |
| 写作准则、微步伴读规范与发布流程 | [SKILL.md](SKILL.md) |
| `lesson.json` 结构（`output` / `tabs` / `switcher` 等） | [references/lesson-format.md](references/lesson-format.md) |
| 去文字化矢量 SVG 与交互帧画法 | [references/illustrations.md](references/illustrations.md) |
| 跨领域讲师风格改写示范 | [references/scientific-examples.md](references/scientific-examples.md) |
| 运行单元测试 | `python -m unittest discover -s tests -v` |
