# 讲义数据结构与排版指南（`lesson.json`）

`scripts/build_lesson.py` 是唯一的讲义构建入口：仅依赖 Python 3 标准库即可产出单文件 `lesson.html`；加 `--pdf` 时自动调用本机 Chrome / Edge 生成视觉一致的流式分页 `lesson.pdf`（安装 PyMuPDF 时额外写入精准侧边书签、统一底部页码并支持 `--preview` 导出逐页 PNG）。

```sh
python "SKILL_DIR/scripts/build_lesson.py" path/to/lesson.json path/to/output --pdf --preview --overwrite
```

## 一、行内富文本语法

几乎所有文本字段（`p`、`lead`、`bullets`、`callout.body`、`compare`、表格单元格、`code_step.goal`、`callouts[].body`、`read_guide`、`qa`）都支持轻量安全的行内 Markdown：

- `**关键词**`：加粗高亮（重要概念、结论对比）。
- `*斜体*`：辅助强调。
- `` `函数或变量名` ``：生成等宽行内代码胶囊（如 `` `SpatialFeaturePlot()` ``、`` `nCount_RNA` ``）。
- `[文字](https://...)`：完整外链。
- 段落中的 `\n\n` 自动分段，单 `\n` 转为换行。

## 二、顶层结构

```json
{
  "title": "主标题",
  "subtitle": "一句副标题，说明这篇讲义带新手搞懂什么",
  "badges": ["新手入门", "Seurat v5", "R 源码精讲"],
  "overview": {
    "title": "读完这份讲义，你将掌握",
    "items": ["重点 1...", "重点 2...", "重点 3..."]
  },
  "coverage": "selected",
  "foot": "页脚左侧说明文字",
  "sources": {
    "main.R": "../../01_source/main.R"
  },
  "sections": [ ... ]
}
```

- `coverage`：默认 `"selected"`（节选骨干代码，保留真实文件名与原始物理行号；允许不同章节交叉回引而不报错）。仅当用户明确要求逐行不省略覆盖全文时设为 `"full"`。
- `sources`：所有路径相对于 `lesson.json` 所在目录解析，文件以 UTF-8 读取（自动处理 BOM）。

## 三、章节（`sections`）与常用版块（`blocks`）

每个 section 包含：
- `id`（可选，目录锚点）、`part`（章眉标签，如 `"模块 1 · 核心概念"`）、`title`、`lead`（引导语）、`page_break`（设为 `true` 时在 PDF 中强制另起一页开始本大章）、`toc_title`（可选，侧边目录短标题）、`blocks`（数组）。

### 1. 标题、正文与列表
- `{"h": "小节标题"}` 或 `{"h": "三级小标题", "level": 3}`
- `{"p": "正文支持 **加粗** 和 `行内代码`..."}`
- `{"bullets": ["**条目一**：解释...", "**条目二**：解释..."]}`
- `{"steps": [{"title": "第一步", "body": "做了什么..."}, ...]}`

### 2. 语义提示框（`callout`）
`callout` 支持 `"concept"`（概念直觉）、`"analogy"`（生活类比）、`"tip"`（实用提示）、`"pitfall"`（新手避坑）、`"summary"`（小结）、`"takeaway"`（核心结论）。
```json
{
  "callout": "analogy",
  "title": "把表达矩阵和坐标表想成“成绩单 + 座位表”",
  "body": "矩阵记录每个位置考了多少分（基因计数），坐标表记录每个座位贴在切片的第几排第几列..."
}
```

### 3. 横向对比（`compare`）与表格（`table`）
- **卡片并排对比**（适合方案优劣、三代平台概览）：
```json
{
  "compare": {
    "title": "三种策略对比",
    "cols": 3,
    "cards": [
      {"badge": "经典 Spot", "title": "Visium V1", "subtitle": "55 µm 圆点", "accent": "blue", "points": ["点与点间有 45 µm 空隙", "..."]}
    ]
  }
}
```
- **结构化对比表**（`highlight_cols` 用 0 起算列号高亮关键列；`mark` 用 `[行, 列]` 标红单元格）：
```json
{
  "compare": {
    "title": "关键参数差异速查",
    "headers": ["维度", "Visium V1", "Visium V2", "Visium HD"],
    "highlight_cols": [3],
    "rows": [
      ["捕获单元", "55 µm 圆点", "55 µm 圆点", "**2 µm 连续方格**"]
    ]
  }
}
```

### 4. 四步代码图解块（`code_step`，核心）
把「目标说明 + 标号高亮源码 + 对应白话拆解 + Input→Output 快照」合为一个紧凑单元：
```json
{
  "code_step": {
    "step_no": "Step 2.1",
    "title": "读入表达矩阵并打包进 Seurat 对象",
    "goal": "先看懂最常遇见的两种磁盘矩阵格式（H5 和 MTX），并建立核心分析对象。",
    "snippets": [
      {"code": ["01-Visium_V1.R", 40, 45], "caption": "方式 A：二进制 H5（最快）"},
      {"code": ["01-Visium_V1.R", 59, 60], "caption": "方式 B：MTX 三件套需手工补行列名"}
    ],
    "callouts": [
      {"mark": 1, "file": "01-Visium_V1.R", "line": 42, "title": "Read10X_h5()", "body": "一次读取矩阵与基因/条码名..."},
      {"mark": 2, "file": "01-Visium_V1.R", "line": 60, "title": "make.unique()", "body": "同名基因自动加 `.1` 避免崩溃..."}
    ],
    "io": {
      "in": [{"name": "filtered_feature_bc_matrix.h5", "shape": "33,538 基因 × 3,813 点", "desc": "稀疏计数矩阵"}],
      "op": "建对象 + 自动算 QC",
      "out": [{"name": "seu (Seurat 对象)", "shape": "RNA assay", "desc": "自动生成 `nCount_RNA` 与 `nFeature_RNA`"}]
    },
    "pitfall": "第 49 行如果把 `raw` 再次赋给 `counts`，前面读入的 `filtered` 会被直接覆盖。"
  }
}
```
注：也可以用 `{"added": "示例命令...", "label": "示意代码", "lang": "r"}` 放补充片段；`line` 支持整数或行号列表（如 `[22, 23]`）。

### 5. 图解与真实结果图（`figure`）
支持 `.svg`（自动校验 `viewBox`、隔离内部 `id` 命名空间并无损内联）与 `.png`/`.jpg`/`.webp`（base64 内嵌），面板数 1–2 个，可配 `read_guide`：
```json
{
  "figure": {
    "tag": "实测结果图 · 乳腺癌切片",
    "title": "纯散点图 vs 叠上 H&E 底图",
    "panels": [
      {"title": "不叠图：六边形散点", "role": "points", "image": "../../03_figures/saved/01-Visium_V1/01-Detected-UMIs.png"},
      {"title": "叠图：H&E + Spot", "role": "overlay", "image": "../../03_figures/saved/01-Visium_V1/02-Detected-UMIs-Spatial.png"}
    ],
    "read_guide": {
      "look": "先对比左图缺口轮廓与右图粉紫组织边缘是否严格贴合。",
      "axes": "颜色映射 `nCount_RNA`（并截断至 q99 防止个别高点拉偏色条）。",
      "takeaway": "能严丝合缝贴合组织切片，说明条码对齐与低分辨率缩放系数正确。"
    }
  }
}
```

### 6. 轻量自测问答（`qa`）
HTML 网页中默认折叠便于主动思考；导出 PDF 时脚本会自动展开显示完整答案与提示：
```json
{
  "qa": [
    {
      "q": "如果忘了 `scale_y_reverse()`，画出来的组织切片会怎样？",
      "hint": "想想照片坐标原点和数学坐标系原点的区别。",
      "a": "图像矩阵行号从上往下增大，而 `ggplot2` 默认 `y` 轴向上增大，结果切片会**上下颠倒**。"
    }
  ]
}
```
