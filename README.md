# 科研代码图解课 · teach-code-visually

将 R、Python 或其他科研分析脚本讲解成**新手一眼能懂**的中文电子图解讲义（**自包含 HTML + 同步精排 A4 PDF**）。

## 核心特点

- **概念全景先行（~30%）**：用生活化类比和横向结构对比表，先讲透背景概念、文件组成与跨版本/平台差异，拒绝一上来硬塞代码。
- **四步代码拆解（~55%）**：采用「**任务目标 → ①②③ 标号高亮代码块（保留原文件名与真实行号）→ 逐点白话拆解 → Input → Output 数据流快照**」，默认精选主干代码跳过重复样板。
- **高清矢量 SVG 图解**：支持内联响应式 SVG（自动隔离内部 ID 防止多图碰撞），覆盖平台物理对比、对象解剖、坐标分层、聚合流水线与局部放大原理；并可配合真实结果图附带结构化读图导览。
- **HTML 与 PDF 统一渲染**：仅用 Python 3 标准库即可生成离线单文件 `lesson.html`（左侧悬浮目录、语法高亮、一键复制代码、折叠自测卡）；搭配本机 Chrome / Edge 即可一键导出视觉完全一致的自然分页 `lesson.pdf`（含侧边书签、矢量页码和自动展开的自测参考思路）。
- **轻量专注**：默认只交付讲义（`lesson.html`、`lesson.pdf` 及独立 `.svg`/图像资产），不强行生成冗余目录、离线练习脚本或繁琐审计清单。

## 快速使用

在对话中直接提供脚本或目录即可，例如：

> 用 $teach-code-visually 带我读这份 Visium V1 / V2 / HD 脚本目录：假设我是空间转录组新手，先对比三代平台差异和核心概念，再讲清主干代码与结果图。

手动从已有 `lesson.json` 构建与导出 PDF：

```sh
# 仅生成自包含 HTML（零第三方依赖，Python 3 标准库即可）
python scripts/build_lesson.py path/to/lesson.json path/to/output --overwrite

# 生成 HTML + 通过本机 Chrome/Edge 导出 A4 PDF + 输出逐页 PNG 供目检
python scripts/build_lesson.py path/to/lesson.json path/to/output --pdf --preview --overwrite
```

如果同时需要定量算术小矩阵或真实底图定位对照 PNG，可继续调用：

```sh
python scripts/illustrate.py path/to/diagram-specs.json path/to/figures
```

## 文档与测试入口

| 内容 | 位置 |
| --- | --- |
| 总规则与三段式教学流程 | [SKILL.md](SKILL.md) |
| `lesson.json` 完整结构与版块规范 | [references/lesson-format.md](references/lesson-format.md) |
| 定制矢量 SVG 规范与选图指引 | [references/illustrations.md](references/illustrations.md) |
| 跨领域科研教学设计范例 | [references/scientific-examples.md](references/scientific-examples.md) |
| 运行单元测试 | `python -m unittest discover -s tests -v` |
