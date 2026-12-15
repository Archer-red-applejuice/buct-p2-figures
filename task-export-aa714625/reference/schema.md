# 要求.json / preflight.json 结构参考（S06 规范导出）

## 技术要求配置文件（要求.json）
脚本按字段名健壮读取，别名兼容；未知字段原样保留、不致崩。

| 键 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| file_name | string | 是 | 目标文件名（含扩展名，缺失时按它推断 format） |
| format | string | 否 | tiff/tif/pdf/eps；缺省按 file_name 扩展名推断 |
| width / height | number | 是* | 物理尺寸（随 unit） |
| unit | string | 否 | inch/in/mm/cm/point/pt，缺省 inch |
| dpi | int | 否 | 栅格分辨率，缺省 300（TIFF 生效） |
| color_mode | string | 否 | RGB / CMYK / grayscale（别名 colorspace/color） |
| compression | string | 否 | tiff: lzw/deflate/zip/jpeg/none；pdf: none 表示关闭压缩 |
| font_embedded | bool | 否 | PDF/EPS 字体嵌入要求，缺省 true |
| transparency | bool | 否 | 是否要求透明度，缺省 false |
| line_width | number | 否 | 期望线宽 pt（源级检查） |
| max_file_size | int | 否 | 文件大小上限字节（别名 file_size_limit） |

*width/height 缺省时沿用作图脚本 Figure 自带 figsize，实测仍报告实际尺寸。

## preflight.json
```
{
  "file_name": "fig_demo.tif",
  "format": "tiff",
  "checks": {
    "<指标>": {"required": <要求值>, "measured": <实测值>, "pass": <bool|null>,
              "method": "<实测方法说明>"}
  },
  "all_pass": <bool>
}
```
- 每个 checks 项的 `measured` 必须来自对真实导出文件的读取（魔数/Dimension/dpi/色彩声明/压缩标签/字节数等），`method` 说明手段；`pass=None` 表示该指标在当前格式不适用（不计入 all_pass）。
- 唯一例外是 line_width：从 Figure 艺术家读取（源级），method 中如实标注「源级检查，非逐像素量测」。
- 检查项随要求动态出现：format / physical_size_in / resolution_dpi / color_mode / compression / font_embedded / transparency / line_width / file_size_bytes。
- all_pass = 所有 pass 非 None 的项全为 True。

## result.json 契约字段
S06 默认 output_contract = ["exported_files", "preflight", "summary"]（若 /input/case.json 提供 output_contract，以它为准并 setdefault 补全）。
- `exported_files`: [{file, format, path}] 导出的图文件。
- `preflight`: preflight.json 的绝对路径字符串。
- `preflight_report`: 完整 preflight 对象（附加冗余，便于一次性读取）。
- case_id / status / sources / uncertainty / change_records 恒有。