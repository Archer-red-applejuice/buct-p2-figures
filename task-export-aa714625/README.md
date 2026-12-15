# artwork-export-preflight —— 科研图规范导出与文件检查（S06）

把「读技术要求 → 调用已有作图脚本 → 导出 TIFF/PDF/EPS → 逐项实测预检 → 写报告」整理成脚本驱动、可复用的 Skill。

## 目录
```
submission/
  SKILL.md
  scripts/export_artwork.py    # 主脚本（位置参数 + scan/verify/export/selftest 双形态）
  scripts/contract_utils.py
  templates/result.template.json
  reference/schema.md
  demo/                        # mock：requirements.json + make_artwork.py
  README.md
  SELF_EVAL.md
  SUBMISSION.md
```

## 调用
```bash
# 平台运行时（位置参数）
python3 scripts/export_artwork.py <要求.json> <作图脚本.py> <输出目录>

# 子命令（README §3 / selftest）
python3 scripts/export_artwork.py scan   --input <要求.json> --work /app/work
python3 scripts/export_artwork.py verify --input /app/work/spec.json --work /app/work
python3 scripts/export_artwork.py export --input /app/work/spec.json --make-script <作图脚本.py> --output /app/output
python3 scripts/export_artwork.py selftest --work /tmp/selftest
```

## 导出与预检实现
- TIFF：Figure 渲染为 RGBA → PIL，支持 RGB/灰度/CMYK 通道、真 dpi、LZW/deflate/zip/jpeg/none 压缩；PIL 读取尺寸/dpi/通道/压缩标签回验。
- PDF/EPS：matplotlib 矢量后端，`pdf.fonttype=42`/`ps.fonttype=42` 嵌入 TrueType 字体；正则读 MediaBox/BoundingBox（点数/72 得物理尺寸）、DeviceRGB/CMYK/Gray 声明、FontFile 嵌入证据。
- preflight.json：每项 `required` / `measured` / `pass` + `all_pass`；measured 全部来自真实文件读取，method 说明手段。

## 失败处理
作图脚本缺失 / 导入失败 → 捕获异常，写结构完整 status=partial 的 result.json + uncertainty，不 exit 1 留空。

## 限制
字体完整合法性、EPS 透明度、线宽逐像素量测不做外部软件深校验，method 中如实标注手段与局限；栅格化不靠改 dpi 标签或插值放大造假。