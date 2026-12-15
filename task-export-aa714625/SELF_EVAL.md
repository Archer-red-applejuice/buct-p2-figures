# SELF_EVAL —— artwork-export-preflight

## 红线自检
- [x] SKILL.md frontmatter 合法，description 无 ASCII `冒号+空格`。
- [x] result.json 覆盖 output_contract 全部字段（finalize setdefault 补全，默认 exported_files/preflight/summary）。
- [x] 空产出兜底：作图脚本缺失/导入失败也写结构完整 status=partial。
- [x] SKILL.md 脚本调用带 `$SKILL_DIR` 前缀 + 工作目录约定。
- [x] 脚本 CLI 满足题眼位置参数形式 `export_artwork.py <要求.json> <作图脚本.py> <输出目录>`，同时提供 scan/verify/export/selftest 四子命令（README §3）。
- [x] preflight 每个字段来自真实文件实测：魔数嗅探格式、PIL 读 TIFF 尺寸/dpi/通道/压缩、PDF 正则读 MediaBox/FontFile、EPS 读 BoundingBox；不谎称外部软件兼容。
- [x] 提交包只文本类（TIFF/PDF/EPS 仅在运行时 /app/output 产出）。

## selftest 结论
`selftest` → PASS：
- scan 归一化 format=tiff、file_name=fig_demo.tif，contract 非空。
- 对 tiff/pdf/eps 三种格式各导出 + preflight，断言导出真实文件存在、format 检查 pass、preflight 含 all_pass、result.json 三契约字段非空。

## mock 案例设计
- `demo/requirements.json`：TIFF、6×4 inch、200 dpi、RGB、LZW、线宽 2.0 pt、≤2MB。
- `demo/make_artwork.py`：`make_figure()` 返回折线 + 轴标签 + 图例的 Figure。
- 覆盖：三种格式分支、物理尺寸换算、颜色空间、压缩、线宽源级校验、文件大小上限、真实实测。

## 已知边界
- TIFF 物理尺寸 = px / dpi；dpi 标签缺失时 physical_size_in 记 None、对应 pass=None（不计入 all_pass），如实报告。
- EPS 字体嵌入按 /FontName 声明做启发式检测，method 中标注非完整合法性校验。