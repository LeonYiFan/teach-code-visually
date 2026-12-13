# 科研代码图解课 · teach-code-visually

把一段 R 或 Python 科研代码讲成一堂中文图解课。读者可以沿着同一个对象，看懂输入、手算中间值，再到输出里找到它。

**同样是 3 个 UMI，为什么一个捕获点检出 2 种基因，另一个只检出 1 种？** 下图用两个模拟捕获点解释计数，再展示矩阵判断、条形码匹配和图像坐标换算。

![四幅教学示意图，依次展示 UMI 组成、非零判断、条形码匹配和坐标缩放](assets/diagram-gallery.png)

[查看 8 页 Python 示例讲义](examples/spot-counts.pdf) · [查看 R 示例代码](assets/tutorial/examples/spot_counts.R) · [查看质量检查单](assets/tutorial/checklist.md)

## 在 Codex 中使用

将本仓库作为一个完整的 Skill 安装，目录名为 `teach-code-visually`。`SKILL.md` 位于仓库根目录。保留 `agents/`、`assets/`、`references/` 和 `scripts/` 的相对位置。可以直接把下面的请求交给 Codex。

> 请从 https://github.com/LeonYiFan/teach-code-visually 安装名为 teach-code-visually 的 Skill，入口是仓库根目录的 SKILL.md。

安装后，新建对话并提供脚本或代码片段。

**读一行代码**

> 用 $teach-code-visually 画一张图解释 `counts[, colSums(counts) >= 3, drop = FALSE]`。选一列刚好等于 3 的数据，再画出把 >= 改成 > 后的变化。

**读一份脚本**

> 用 $teach-code-visually 带我读这份 R 脚本。先画整体思路，再按原始行号分段。用同一个样本贯穿输入、矩阵变换和结果图。给出中文 PDF、练习代码和检查方法，标明模拟数据与实际运行范围。

## 在本地复现示范课

以下命令从仓库根目录运行。示例使用模拟计数，无需下载组织样本。使用 Python 3，建议新建虚拟环境。若本机的命令为 `python3`，将下文的 `python` 换成 `python3`。

```sh
python -m pip install PyMuPDF
python scripts/tutorial_project.py new demo --demo python
python demo/02_code/verify.py
python scripts/build_lesson.py demo/04_handout/plan.json demo/04_handout/v01 --proof
python scripts/tutorial_project.py check demo --rendered 04_handout/v01
```

打开 `demo/04_handout/v01/lesson.pdf` 或 `lesson.html`。同目录下的 `proof/` 包含逐页预览。再次运行时使用新的项目名或版本目录，避免覆盖已有结果。只生成 HTML 时，可省略 `--proof` 和依赖安装，未安装 PyMuPDF 时示范课使用对照表。

要生成 R 示范课，使用 `python scripts/tutorial_project.py new demo-r --demo r`，将后续排版命令中的项目目录换为 `demo-r`。运行 R 练习需要本机安装 R。

## 复用图形与教程模板

有真实影像时，按[原图与定位层](references/illustrations.md#原图与定位层)使用 `registered`。它把同一张 PNG 并排画两次，右侧单独加定位标记。讲义支持标明原色底图、纯点图、叠加图与示意图。`check --rendered` 还会核对 `role` 为 `source` 的 PNG 在 PDF 中的解码像素、尺寸和放置方向。配准与遮挡需另行目检。

```sh
python scripts/illustrate.py assets/diagram-examples.json figures --pdf
```

命令输出四张 PNG 和一本矢量 PDF 图册。换题时复制 JSON，按新数据修改编号、单位、图题和结论。示意组织纹理及坐标标定均为教学模拟。

| 需要做什么 | 入口 |
| --- | --- |
| 查看讲解流程和交付约定 | [SKILL.md](SKILL.md) |
| 从自己的脚本建立教程草稿 | [项目结构与八个教学环节](references/tutorial-template.md) |
| 配置讲义、原始行号和配图 | [讲义排版指南](references/render.md) |
| 重绘矩阵、匹配和空间坐标示意图 | [绘图指南](references/illustrations.md) |
| 核对统计单位和科研解释 | [科研范例](references/scientific-examples.md) |

项目工具负责建目录、排版和核对文件结构。真实课题的科学解释、图注和练习需要按本次输入填写。结构检查不会执行用户的原始分析脚本。分享成果前请核对数据来源，移除敏感信息。
