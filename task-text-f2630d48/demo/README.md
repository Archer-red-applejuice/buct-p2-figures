# demo 示例（自建 mock，仅供 selftest 与人工参考）

`case.json` + `materials/fig1.svg` 构成一个最小文字修正案例：
- 图中错别字 `EGFR 受休`（应为 `受体`），专有名词 `AKT`，还有 rect/path 图形。
- target_language = ["en", "zh"]，只按 case 指定的语言出版本。

`scripts/text_fix.py selftest` 端到端跑通并断言图形零改动、标签替换成功、label_check 证据完整。