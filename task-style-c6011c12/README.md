# figure-style-unify —— 系列科研图风格统一

把一组科研插图（机制图/示意图/数据图）重绘为风格统一的可编辑 SVG，产出 PNG 预览、asset-to-stage 资产对应映射与可复用 style 配置。红线：保留原科学内容、布局方向与节点数，只统一风格不改科学事实。

## 目录
```
submission/
  SKILL.md                       # skill 定义（frontmatter + 工作流 + 契约）
  scripts/style_unify.py         # scan/verify/export/selftest 四子命令
  scripts/contract_utils.py      # 通用契约工具（复用 _shared）
  templates/result.template.json # result.json 模板
  reference/schema.md            # figure_model.json 结构参考
  demo/                          # 自建 mock 案例（selftest 用）
  README.md
  SELF_EVAL.md
```

## 用法
```bash
python3 scripts/style_unify.py scan   --case /input/case.json --input <材料> --work /app/work
python3 scripts/style_unify.py verify --input /app/work/figure_model.json --work /app/work
python3 scripts/style_unify.py export --input /app/work/figure_model.json --work /app/work --output /app/output
python3 scripts/style_unify.py selftest --work /tmp/selftest
```

## 渲染路线（真实、确定性、可编辑）
- SVG：纯 Python 字符串生成，`<text>` 文本层 + `<g id>`/`<rect>`/`<ellipse>`/`<path>`，不转路径、不依赖 matplotlib。
- PNG 预览：matplotlib 按同一 figure_model 真渲染；字体缺 CJK 时诚实降级并记 uncertainty。
- 空产出兜底：图读不到/渲染失败也写结构完整 `status=partial` 的 result.json。

## 演示
`demo/` 提供 mock 案例（机制图 SVG 素材 + 文字描述）。运行 `selftest` 可端到端验证 scan→verify→export 全链与契约覆盖。
