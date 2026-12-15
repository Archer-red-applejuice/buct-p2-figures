# 提交说明 —— artwork-export-preflight（S06 规范导出）

## 好任务
科研图「预览正常但导出后文字裁切、符号缺失、指标不符」是常见交付痛点。本 Skill 面向已有 matplotlib 作图脚本的出图交付：按技术要求导出 TIFF/PDF/EPS，并对真实文件逐项预检。明确不处理：从零新建科学数据分析、外部专业软件（如 Adobe）兼容性深校验、栅格化细节的原生高分辨率恢复（不靠改 dpi 标签或插值放大造假）。

## 好作品
入口 SKILL.md + 主脚本 `scripts/export_artwork.py`（位置参数与 scan/verify/export/selftest 双形态）+ contract_utils + schema/模板 + demo mock。
- 导出：TIFF 走 PIL（真 dpi、RGB/灰度/CMYK、LZW/deflate 等压缩）；PDF/EPS 走 matplotlib 矢量后端并嵌入 TrueType 字体。
- 预检：每个预检指标 `required/measured/pass`，measured 全部来自真实文件读取（魔数、PIL、正则读 PDF/EPS 头部），method 说明手段；线宽为源级检查并如实标注。
- 契约：result.json setdefault 补全 output_contract，空产出 partial 兜底。

## 好效果
用自建 mock（6×4 inch、200 dpi、RGB、LZW、线宽 2.0）跑 `selftest`，对 TIFF/PDF/EPS 三种格式逐一真实导出并预检，format 检查全过、preflight.json 真实生成、result.json 契约字段非空。仍会失败/受限：作图脚本返回非 Figure 对象、要求不支持的格式、缺 dpi 标签的 TIFF（如实记 physical_size pass=None）；这些均在 uncertainty/method 中明示。