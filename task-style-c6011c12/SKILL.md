---
name: figure-style-unify
description: '科研绘图·系列图风格统一：把一组科研插图（机制图/示意图/数据图）重绘为风格统一的可编辑 SVG，产出 PNG 预览、asset-to-stage 资产对应映射与可复用 style 配置。保留原科学内容、布局方向与节点数，只统一配色/字体/字号/线宽，不改科学事实。Use when unifying the visual style of a series of scientific figures while preserving scientific content, layout direction, and node counts.'
version: 1.0.0
tags:
  - bohrium
  - figures
  - svg
  - style-unify
---

# figure-style-unify —— 系列科研图风格统一

## 工作目录约定
- `$SKILL_DIR` 指向本 skill 根目录；脚本在 `$SKILL_DIR/scripts/style_unify.py`。
- 输入：`/input/case.json` + `/input/task.md`；材料通常在 case.json 的 input 字段指明的目录或 `/input` 下。
- 工作目录 `/app/work`（写中间产物）；结果目录 `/app/output`（写 result.json 与可编辑产物）。

## 硬规则（必须逐条遵守）
1. **只统一风格，不改科学事实**：保留原科学内容、每张图的布局方向（orientation）、节点数（origin_node_count）不得增减节点/边，不得改写语义。违规直接判失败。
2. **可编辑矢量源**：SVG 必须由脚本 `style_unify.py` 真实生成，文本用 `<text>` 元素、图形用 `<g id>`/`<rect>`/`<ellipse>`/`<path>`，禁止把文字转成路径、禁止手写静态 SVG 冒充渲染。
3. **PNG 预览真实渲染**：PNG 由脚本用 matplotlib 按同一 figure_model 渲染；不得复制/伪造二进制，PNG 只在 `/app/output` 产出。
4. **逐元素溯源**：每个 asset 与每个节点都要 `source: {file, line, quote}`，quote 为原文逐字引用；节点数保留依据来自原文，写入 `origin_node_count`。
5. **result.json 覆盖 output_contract 全部字段**：用 `contract_utils.ensure_fields`/`finalize` 补全，缺失字段写占位并记 gaps，禁止整字段省略。
6. **诚实**：`status` 只能 ok/partial；`sources`/`uncertainty` 必须真实；材料读不到就降级 partial，禁止编造或谎称“已用外部软件校验”。
7. **预算**：S0 scan 与 S5 verify/export 零模型请求，模型只用于 S1–S4 读图与建模。

## 适用场景
一组科研插图需要统一视觉风格（同一系列机制图/示意图/技术路线图/数据图），要求：可编辑 SVG、PNG 预览、素材与阶段对应关系、可复用样式配置。

## 输入契约（脚本 CLI）
```
python3 $SKILL_DIR/scripts/style_unify.py scan   --case /input/case.json --input <材料目录> --work /app/work
python3 $SKILL_DIR/scripts/style_unify.py verify --input /app/work/figure_model.json --work /app/work
python3 $SKILL_DIR/scripts/style_unify.py export --input /app/work/figure_model.json --work /app/work --output /app/output
python3 $SKILL_DIR/scripts/style_unify.py selftest --work /tmp/selftest
```
- `scan` 零模型：抽取 SVG 文本/形状、图片清单、文本文档预览，写 `/app/work/extracted.json`、`contract.json`、`case_id.txt`。
- `verify` 零模型：校验结构与契约覆盖，FAIL 则 exit 1。
- `export` 零模型：渲染 SVG + PNG + style.json + asset_to_stage.json，写 result.json。

## 工作流（六阶段）
- **S0 scan（零模型）**：跑 `scan`，读 `/app/work/extracted.json` 得到素材清单、SVG 文本、图片清单、output_contract 字段。
- **S1 读原图**：逐张读原图（矢量优先读 `<text>`/形状，栅格用视觉/OCR），记录每张图的科学内容、布局方向、节点清单（含数量）、资产清单。
- **S2 设计统一风格**：定 style 配置（colors/font_family/font_size_base/title_size/label_size/line_width/node_width/node_height/corner_radius/arrowhead），一套配置套用所有图。
- **S3 建模**：写 `/app/work/figure_model.json`（schema 见下），每张图带 `origin_node_count` 与节点/边/阶段；写 `asset_map` 逐资产映射。
- **S4 契约对齐**：读 `/app/work/contract.json` 的 fields，把每个字段的实际结果作为 figure_model.json **顶层同名字段**写入（例如字段 `summary`/`style_config` 已由 export 兜底，字段名不同则显式补一个同名字段）；导出前跑一遍 verify。
- **S5 verify+export（零模型）**：`verify` 通过后 `export` 渲染并写 result.json；若 verify FAIL，修 model 再跑。

## figure_model.json 结构
```json
{
  "case_id": "…",
  "style": {
    "name": "series-unified",
    "colors": {"primary": "#2C6FBB", "secondary": "#E8A33D", "accent": "#4CAF50",
               "text": "#1A1A1A", "edge": "#5B5B5B", "background": "#FFFFFF", "fill": "#EDF3FB"},
    "font_family": "DejaVu Sans",
    "font_size_base": 16, "title_size": 22, "label_size": 12,
    "line_width": 2.0, "node_width": 130, "node_height": 56,
    "corner_radius": 8, "arrowhead": "solid"
  },
  "figures": [
    {
      "id": "fig_mechanism", "title": "…",
      "canvas": {"width": 1600, "height": 900},
      "orientation": "left-to-right",
      "origin_node_count": 4,
      "stages": [{"id": "s1", "label": "Input", "x": 0.05, "y": 0.08, "w": 0.42, "h": 0.84}],
      "nodes": [
        {"id": "n1", "label": "EGFR", "shape": "box", "x": 0.18, "y": 0.45, "w": 130, "h": 56,
         "stage_id": "s1", "asset_id": "A1", "fill": "primary",
         "source": {"file": "materials/fig1.md", "line": 1, "quote": "原文逐字引用"}}
      ],
      "edges": [{"id": "e1", "from": "n1", "to": "n2", "type": "activate", "label": "P"}]
    }
  ],
  "asset_map": [
    {"asset_id": "A1", "asset_label": "EGFR receptor", "figure_id": "fig_mechanism",
     "stage_id": "s1", "node_id": "n1", "position": {"x": 0.18, "y": 0.45},
     "source": {"file": "materials/fig1.md", "line": 2, "quote": "A1: EGFR 受体图标"}}
  ],
  "sources": ["materials/fig1.md:1"],
  "uncertainty": []
}
```
- 坐标：`node.x/y` 为归一化中心点 (0–1)，`node.w/h` 为像素宽高；`stage.x/y/w/h` 为归一化左上角+宽高。
- `shape` 支持 box / pill / ellipse / circle / diamond。
- `fill` 取 style.colors 的键（primary/secondary/accent/fill）。

## 输出契约
- `/app/output/result.json`：`case_id`、`status`、`sources`、`uncertainty` + output_contract 全部字段（由 `finalize` setdefault 补全）。
- 可编辑产物：`<figure_id>.svg`（每个图一个）、`style.json`（可复用样式）、`asset_to_stage.json`（资产映射）。
- PNG 预览：`<figure_id>.png`（仅运行时 `/app/output`，不进提交包）。
- 语义兜底字段名：`figures`/`svg_files`（SVG 文件名列表）、`png_previews`、`style_config`、`asset_to_stage_mapping`、`summary`。契约字段名不同时，S4 显式补同名字段。

## 预算与降级
- 模型请求只用于 S1–S4；每张图读一次、建模一次，总请求远低于 64。
- 图读不到/渲染失败：export 仍写结构完整 `status=partial` 的 result.json，`uncertainty` 记“PNG 渲染失败/材料缺失 X”，对应字段写占位。
- 中文字体缺 CJK 时：SVG 文本层保持可编辑（不影响），PNG 预览用英文 label，uncertainty 记录字体降级。

## 质量自检（交付前）
- `python3 $SKILL_DIR/scripts/style_unify.py selftest --work /tmp/selftest` 全 PASS。
- 逐节点核对：原图节点数 == figure 的 origin_node_count == nodes 数量；边不引用不存在的节点。
- 逐资产核对：asset_map 覆盖所有 asset_id，且每条有 figure_id/stage_id/source.quote。
- result.json 每个契约字段非空、非占位（除非材料确实缺失）。
- SVG 用文本编辑器打开能看到 `<text>` 中文/英文标签，不是 path。

## 失败模式
- verify FAIL：契约字段缺、节点数不一致、asset 映射遗漏、style 缺键 → 修 model 重跑。
- 原图为栅格且 OCR 不可靠：节点清单以原文文字描述为准，uncertainty 记录 OCR 置信度。
- 多图风格不一致：全部图共用同一 `style`，禁止逐图自定颜色。
