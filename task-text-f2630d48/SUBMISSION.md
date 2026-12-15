# 提交说明 —— figure-text-fix-bilingual（G04 文字修正·双语）

## 好任务
科研图中文字修正与多语言标签是出版/投稿的高频刚需，且红线清晰（只改文字层、不擅自翻译术语、目标语言只按 case 指定），评测可自动化（文字修正正确性、图形是否保持原样、标签核对完整性）。

## 好作品
- **只改文字层的手术式重绘**：SVG 仅替换 `<text>` 内文本，其余元素逐字节保留，并用“掩码比对”输出 `text_layer_only`/`graphics_unchanged_evidence` 证据，诚实可复核。
- **逐字溯源**：每条标签 `source.quote` 为图中精确原文；错别字修正带 `note` 说明依据。
- **契约兜底**：finalize setdefault 补全 output_contract；源图读不到也写 status=partial。
- **零模型脚本层**：scan/verify/export/selftest 全零模型，预算只花在读图取字与建模。

## 好效果
`selftest` 端到端 PASS：错别字 `EGFR 受休`→`EGFR receptor`（en）/`EGFR 受体`（zh），专有名词 AKT unchanged，rect/path 图形逐字节零改动，label_check 输出原文↔译文↔位置。