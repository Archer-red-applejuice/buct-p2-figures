---
name: artwork-export-preflight
description: 按给定技术要求规范导出科研图稿为 TIFF/PDF/EPS，并对真实生成的文件逐项实测预检（格式/物理尺寸/分辨率/颜色模式/压缩/字体嵌入/透明度/线宽/文件大小），产出 required vs measured vs pass 的 preflight.json 与 result.json。适用于已有 matplotlib 作图脚本的出图与交付检查。
version: 1.0.0
tags: [bohrium, figures, export, preflight, tiff, pdf, eps]
---

# artwork-export-preflight —— 科研图规范导出与文件检查（S06）

## 工作目录约定
本 skill 根目录记为 `$SKILL_DIR`（evaluator 挂载为 `/app/submission`，官方 harness 装在 `/skills/weekly-skill`）。运行时：
- 输入 `要求.json` / `作图脚本.py` 由平台随案例提供（路径见 case.json 或 task.md 指引，缺省 `/input/`）。
- 中间产物写入 `/app/work`，最终结果写入 `/app/output`。
- 所有脚本调用必须带 `$SKILL_DIR` 前缀，禁止裸写路径。

## 用途
已有 matplotlib 作图脚本（含 `make_figure()` 返回 Figure）时，按技术要求配置导出为目标格式，并对导出文件做**基于真实读取**的预检，避免「预览正常但导出后裁切/符号缺失/文件打不开/指标不符」。

## 触发条件
任务要求按给定 file_name/format/尺寸/分辨率/颜色空间等规范导出科研图并做文件检查时使用。

## 输入 / 输出
输入：技术要求配置文件（JSON）+ 作图脚本（`.py`，提供 `make_figure()`）。
输出（写入 `/app/output`）：
- 按 `file_name` 命名的图文件（TIFF/PDF/EPS）。
- `preflight.json`：每项指标 `required` / `measured` / `pass` + `all_pass`，measured 全部来自真实文件实测。
- `result.json`：符合平台统一约定（case_id + output_contract 全字段 + status + sources + uncertainty）。

## 六阶段工作流
1. S0 抽取：读要求.json，归一化 format/尺寸/dpi/颜色空间/压缩/字体/透明度/线宽/大小上限；定位作图脚本。零模型。
2. S1 理解：确认目标格式、单位换算、潜在陷阱（裁切、字体、颜色空间）。模型步骤。
3. S2 建模：组织成 spec（脚本内部 normalize_spec），判断哪些指标在当前格式适用（如 dpi 仅 TIFF）。模型步骤。
4. S3 执行：调用脚本导出。TIFF 走 PIL（可控制颜色空间与压缩、真 dpi）；PDF/EPS 走 matplotlib 矢量后端（pdf.fonttype=42 / ps.fonttype=42 嵌入字体）。零模型导出。
5. S4 预检：`<main>.py` 对每个导出文件**实测**（魔数嗅探格式、PIL 读 TIFF 尺寸/dpi/通道/压缩、正则读 PDF MediaBox/FontFile、EPS BoundingBox），生成 preflight.json。零模型。
6. S5 收尾：写 result.json（setdefault 补全契约字段），诚实 status=ok/partial；不支持/未测项写 uncertainty。

## 调用脚本
```bash
# 平台规定的位置参数形式（推荐，Agent 直接用）
python3 "$SKILL_DIR/scripts/export_artwork.py" <要求.json> <作图脚本.py> <输出目录>

# 通用子命令形式（README §3 约定 / evaluator 前置检查）
python3 "$SKILL_DIR/scripts/export_artwork.py" scan   --case /input/case.json --input <要求.json> --work /app/work
python3 "$SKILL_DIR/scripts/export_artwork.py" verify --input /app/work/spec.json --work /app/work
python3 "$SKILL_DIR/scripts/export_artwork.py" export --input /app/work/spec.json --work /app/work --output /app/output --make-script <作图脚本.py>
python3 "$SKILL_DIR/scripts/export_artwork.py" selftest --work /tmp/selftest
```

## 判断规则
- 实测数据必须来自真实导出文件；没有外部软件实测的，绝不声称「该软件兼容已验证」。
- 栅格化输出不得靠改文件头 dpi 标签或插值放大谎称「恢复原生高分辨率细节」。
- 某项指标当前格式不适用（如 PDF 无栅格 dpi）时，pass 记 true 并在 method 说明「矢量格式，与分辨率无关」，不造假数值。
- 颜色空间/压缩/尺寸等实测与要求不符 → 对应 pass=false，all_pass=false，status=partial。

## 异常处理 / 失败降级
- 作图脚本无法 import 或缺 make_figure 时：异常被捕获，仍写结构完整 result.json（status=partial + uncertainty 记录），不 exit 1 留空。
- 输出目录不存在自动创建；要求.json 缺 width/height 时沿用作图脚本 figsize 并如实报告实测尺寸。
- 不支持的格式 → 明确报错并 partial 兜底。

## 已知限制
- 字体「完整合法性」、EPS 透明度、线宽逐像素量测等，不做外部软件深校验，仅在 method 中如实标注所用手段与局限。