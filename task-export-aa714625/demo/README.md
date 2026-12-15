# demo 示例（自建 mock，仅供 selftest 与人工参考）

- `requirements.json`：一条典型规范导出要求（TIFF、6×4 inch、200 dpi、RGB、LZW 压缩、线宽 2.0 pt、≤2MB）。
- `make_artwork.py`：提供 `make_figure()` 返回一个 matplotlib Figure（折线 + 轴标签 + 图例）。

`scripts/export_artwork.py selftest` 会把这组 mock 跑通 TIFF/PDF/EPS 三种格式，断言：
- 导出文件真实存在，格式魔数正确；
- preflight.json 含 required/measured/pass/all_pass，且 format 检查通过；
- result.json 覆盖契约字段且非空。