# 提交说明 —— figure-style-unify（G01 系列风格统一）

## 好任务
把一组科研插图统一为同一种视觉风格，输出可编辑 SVG + PNG 预览 + 资产到阶段映射 + 可复用 style 配置。这是科研出版中极常见的真实需求（系列机制图/示意图风格不统一），红线明确（保留科学内容/布局方向/节点数），评测可自动化（风格一致性、科学内容保留、映射完整、配置可复用）。

## 好作品
- **脚本驱动、确定性、可编辑**：SVG 由纯 Python 字符串生成，文本保留 `<text>` 元素不转路径；PNG 由 matplotlib 按同一中间模型真实渲染，杜绝“手写静态图冒充渲染”。
- **逐元素溯源**：每个节点、每条边、每个资产都带 `source: {file, line, quote}` 原文逐字引用；`origin_node_count` 强制核对节点数不增减。
- **契约兜底**：复用 `contract_utils`，export 对 output_contract 全部字段 setdefault 补全；图读不到也写结构完整 `status=partial` 的 result.json。
- **零模型脚本层**：scan/verify/export/selftest 全零模型，模型预算只花在读图与建模。

## 好效果
`selftest` 端到端 PASS：scan→verify（fail_count=0）→export 产出可编辑 SVG（含 `<text>`）、真实 PNG 预览、style.json、asset_to_stage.json、result.json（契约字段全覆盖）。