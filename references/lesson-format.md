# 讲义数据结构与版块指南（`lesson.json`）

`scripts/build_lesson.py` 接收 UTF-8 编码的 `lesson.json`，生成极简出版风 `lesson.html` 与同步分页 `lesson.pdf`。

```sh
python "SKILL_DIR/scripts/build_lesson.py" path/to/lesson.json path/to/output --pdf --preview --overwrite
```

## 一、行内富文本

除等宽源码和 `output` 外，其余文本均支持嵌套行内 Markdown：`**加粗**`、`*斜体*`、`` `行内代码` ``（支持 `**\`code\`**` 组合）以及 `[文字](https://...)`，`\n\n` 自动分段。

## 二、核心版块类型（`sections[].blocks`）

### 1. 微步代码讲解（`code_step` + `output`）
**铁律**：每个 `code_step` 只放 1 小段核心代码（3–12 行），不要堆 3–4 段造成跨页分离。只在同时有 2–3 个隐蔽关键行时放 `callouts` 标号；配合 `output` 直接展示运行后前几行的真实长相：

```json
{
  "code_step": {
    "step_no": "2.1",
    "title": "按条码重排坐标表，挂进 spatial 槽",
    "goal": "表达矩阵和位置表在磁盘上各排各的顺序，直接硬拼会把基因涂到别的点上。",
    "snippets": [
      {"code": ["01-Visium_V1.R", 107, 116]}
    ],
    "output": {
      "label": "head(coords) 对齐后前 3 行",
      "text": "                   coords_1 coords_2\nAAACAAGTATCTCCCA-1    17428    15937\nAAACACCAATAACTGC-1    19102    14890"
    },
    "callouts": [
      {"mark": 1, "file": "01-Visium_V1.R", "line": 108, "title": "V1 无表头", "body": "文件没有列名，必须 `header = FALSE` 再补。"},
      {"mark": 2, "file": "01-Visium_V1.R", "line": 114, "title": "先列后行", "body": "`imagecol` 才是 X，`imagerow` 才是 Y。"}
    ],
    "pitfall": "第 116 行若漏写 `coords[Cells(seu), ]`，点云会呈随机雪花状。"
  }
}
```
注：独立控制台快照也可直接写为 `{"output": {"label": "...", "text": "..."}}` 放在 `blocks` 中。

### 2. 跨方案/版本代码对比切换（`tabs`）
网页端用简洁标签页一键切换，打印 PDF 时自动展开并带小标题依次展示：
```json
{
  "tabs": {
    "title": "同一动作对比：三种平台怎么读入位置表？",
    "items": [
      {
        "label": "Visium V1（无表头 CSV）",
        "blocks": [
          {"code": ["01-Visium_V1.R", 107, 110]},
          {"p": "只能用 `read.table(..., header = FALSE)` 并手动按顺序填 5 个列名。"}
        ]
      },
      {
        "label": "Visium HD（Parquet）",
        "blocks": [
          {"code": ["02-VisiumHD-bins.R", 97, 98]},
          {"p": "几十万行格子改用二进制 Parquet，必须用 `arrow::read_parquet()`。"}
        ]
      }
    ]
  }
}
```

### 3. 交互状态视觉演示（`switcher`）
网页端点击胶囊按钮即时切换内联 SVG 与解读文字；PDF 导出时隐藏按钮并显示 `print_image`（推荐提供一张 1 页放得下的横向对比合图）：
```json
{
  "switcher": {
    "title": "交互体验：同一个组织区域，不同捕获尺度看见了什么？",
    "hint": "网页端点击切换视角",
    "items": [
      {"label": "V1/V2 · 55 µm 圆点", "badge": "盲区 45 µm", "image": "figures/demo_spot.svg", "note": "每个圆点里混着 1–10 个细胞，下游需做细胞类型反卷积。"},
      {"label": "HD · 8 µm 方格", "badge": "近单细胞", "image": "figures/demo_8um.svg", "note": "密铺无盲区，接近单细胞分辨率，但方形网格可能切过细胞边缘。"}
    ],
    "print_image": "figures/02_visium_compare_print.svg",
    "print_caption": "同一块粉紫细胞在三代捕获方式下的空间覆盖对比。"
  }
}
```

### 4. 图形面板（`figure`）
支持 `.svg`（自动校验并隔离 `id`）与 `.png`/`.jpg`。原理图建议用弹性 `notes`（1–2 条精华提示），**只有真正有坐标轴/色标的实测结果图**才配 `read_guide`：
```json
{
  "figure": {
    "tag": "实测图 · 乳腺癌 V1",
    "title": "纯散点 vs 叠加 H&E 底图",
    "panels": [
      {"title": "不叠图 (L129)", "image": ".../01-Detected-UMIs.png"},
      {"title": "叠图 (L156)", "image": ".../02-Detected-UMIs-Spatial.png"}
    ],
    "notes": [
      "左图最外圈那圈灰点是组织外芯片空白区（raw 矩阵保留下来的）；右图已自动滤除。",
      "X/Y 是全分辨率像素坐标，色标 `nCount_RNA` 截断在 q99。"
    ]
  }
}
```

### 5. 出版边注（`callout`）、对比表（`compare` / `table`）与思考题（`qa`）
- `callout`：`"concept"` / `"analogy"` / `"tip"` / `"pitfall"` / `"summary"`。
- `table` / `compare`：支持 `highlight_cols`（0 起算列索引高光）与 `mark`（`[r, c]` 高亮单元格）。
- `qa`：HTML 折叠展示，PDF 自动展开完整答案。
