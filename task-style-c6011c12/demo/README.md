# demo 示例（自建 mock，仅供 selftest 与人工参考）

`case.json` + `materials/` 构成一个最小风格统一案例：
- fig1.md：机制图文字描述（EGFR→AKT，含 A1/A2 资产）。
- fig1.svg：简化的原始 SVG（含 2 条 `<text>` 与 1 个 `<rect>`）。

`scripts/style_unify.py selftest` 会自建等价 mock 并端到端跑通 scan→verify→export，产出统一风格 SVG + PNG 预览 + asset_to_stage 映射 + style.json。