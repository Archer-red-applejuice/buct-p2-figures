# SELF_EVAL —— figure-text-fix-bilingual

## 红线自检
- [x] SKILL.md frontmatter 合法，description 无 ASCII `冒号+空格`。
- [x] result.json 覆盖 output_contract 全部字段（finalize setdefault 补全）。
- [x] 空产出兜底：源图读不到也写结构完整 status=partial。
- [x] SKILL.md 脚本调用带 `$SKILL_DIR` 前缀 + 工作目录约定。
- [x] 目标语言只按 case 指定（scan 抽取 hint_target_language），不擅自翻译方向/术语（changed=false + uncertainty）。
- [x] 只改文字层：SVG 手术式替换 + 掩码比对证据；不触碰 rect/path/图形元素。
- [x] 渲染基于真实文件实测；提交包只文本类。

## selftest 结论
`selftest` → PASS：
- scan 抽取 2 条 SVG 文本、目标语言提示 ["en","zh"]、3 个契约字段。
- verify fail_count=0（契约覆盖 + 每语言译文齐全 + touch_graphics=false）。
- export 产出 fig1_en.svg、fig1_zh.svg、label_check.json、result.json。
- 断言：`EGFR 受休`→`EGFR receptor`，`<rect>`/`<path>` 图形逐字节未变，`text_layer_only=true`（掩码比对 identity）。

## mock 案例设计
- `demo/`：`case.json`（output_contract=["updated_figures","label_check","summary"]，input.target_language=["en","zh"]）+ `materials/fig1.svg`（含错别字 `EGFR 受休`、`AKT`，rect+path 图形）。
- 覆盖：错别字修正（受休→受体）、双语（en/zh）、专有名词不变（AKT changed=false）、只改文字层证据。

## 已知边界
- 栅格图需 OCR/视觉先定位文字坐标再叠字；OCR 不确定时 changed=false 并记录 uncertainty。
- PNG 预览仅栅格输入时产出（SVG 输入的更新图即修正后 SVG，不伪造栅格预览）。