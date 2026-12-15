# SELF_EVAL —— figure-style-unify

## 红线自检
- [x] SKILL.md frontmatter 合法（yaml.safe_load 通过，name/description 为字符串，version/tags 正确），description 无 ASCII `冒号+空格`。
- [x] result.json 覆盖 output_contract 全部字段（contract_utils.ensure_fields/finalize setdefault 补全）。
- [x] 空产出兜底：图读不到/渲染失败也产出结构完整 status=partial 的 result.json。
- [x] SKILL.md 脚本调用带 `$SKILL_DIR` 前缀，开头写工作目录约定。
- [x] 读实际文件不假设；诚实 status/sources/uncertainty；渲染基于真实文件实测（SVG/PNG 均为脚本真实生成）。
- [x] 保留原科学内容、布局方向（orientation）、节点数（origin_node_count 核对）。
- [x] 提交包只文本类（SVG 文本可进包），PNG 只在运行时 /app/output 产出。

## selftest 结论
`python3 scripts/style_unify.py selftest --work /tmp/selftest` → PASS：
- scan 抽取 2 条 SVG 文本、2 个素材文件、5 个契约字段。
- verify fail_count=0（契约覆盖 + 节点数保留 + asset 映射完整 + style 完整）。
- export 产出 `fig_mechanism.svg`（含 `<text>` 可编辑文本层）、`fig_mechanism.png`（真实渲染 42KB）、`style.json`、`asset_to_stage.json`、`result.json`（5 字段全覆盖）。

## mock 案例设计
- `demo/`：`case.json`（output_contract 5 字段）+ `materials/fig1.md`（机制图文字描述：EGFR→AKT，含 A1/A2 资产）+ `materials/fig1.svg`（含 2 条 `<text>` 与 1 个 `<rect>`）。
- 覆盖：SVG 文本抽取、节点数保留核对、asset→stage 映射溯源、统一 style 渲染、PNG 预览真实生成、契约 setdefault 兜底。

## 已知边界
- 栅格原图需 Agent 视觉/OCR 提取节点（scan 零模型只记录清单）。
- CJK 标签在 PNG 预览中受本机字体限制可能降级为英文 label（SVG 文本层不受影响）。
