# figure-text-fix-bilingual —— 图中文字修正·双语

识别图中文字（矢量 SVG 直接读 `<text>`，栅格用 OCR/视觉），按 case 指定 target language 修正/更新文字，用脚本做“只改文字层”的手术式重绘 SVG，产出各语言版本更新图 + 标签核对结果（原文↔译文↔位置）。

## 目录
```
submission/
  SKILL.md
  scripts/text_fix.py           # scan/verify/export/selftest
  scripts/contract_utils.py
  templates/result.template.json
  reference/schema.md
  demo/                         # 自建 mock（含错别字 SVG）
  README.md
  SELF_EVAL.md
```

## 用法
```bash
python3 scripts/text_fix.py scan   --case /input/case.json --input <材料> --work /app/work
python3 scripts/text_fix.py verify --input /app/work/label_model.json --work /app/work
python3 scripts/text_fix.py export --input /app/work/label_model.json --work /app/work --output /app/output
python3 scripts/text_fix.py selftest --work /tmp/selftest
```

## 只改文字层实现
- SVG：仅替换 `<text>` 内文本，其余元素逐字节保留；用“掩码比对”证明非文本元素零改动。
- 栅格：PIL 在底图上叠加文字，底图不触碰。
- 证据：`label_check.json` 中每条 `text_layer_only` + `graphics_unchanged_evidence`。

## 演示
`demo/` 提供含错别字（`EGFR 受休`）的 SVG mock；`selftest` 端到端跑通并断言 rect/path 图形零改动、`EGFR receptor` 替换成功。