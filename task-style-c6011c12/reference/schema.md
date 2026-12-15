# figure_model.json 结构参考（G01 风格统一）

中间产物 `/app/work/figure_model.json` 由 Agent 在 S3 建模阶段写入，S5 export 据此确定性渲染。字段说明：

## 顶层
| 键 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| case_id | string | 是 | 用例 id |
| style | object | 是 | 一套统一风格配置，套用全部图 |
| figures | list[object] | 是 | 每张要重绘的图 |
| asset_map | list[object] | 是 | 每个图形资产 → 所在图/阶段/位置 |
| sources | list[string] | 否 | 溯源（`文件:行号`） |
| uncertainty | list[string] | 否 | 不确定项/降级说明 |

> 契约对齐：把 case.json `output_contract` 的每个字段名作为顶层键显式写入实际结果（export 会原样并入 result.json 并 setdefault 兜底）。

## style
| 键 | 说明 | 默认 |
| --- | --- | --- |
| name | 风格名 | series-unified |
| colors | {primary, secondary, accent, text, edge, background, fill}（十六进制） | 见 SKILL.md |
| font_family | 字体族 | DejaVu Sans |
| font_size_base / title_size / label_size | 节点字/标题/标签字号 | 16/22/12 |
| line_width | 线宽 | 2.0 |
| node_width / node_height | 节点默认像素宽/高 | 130/56 |
| corner_radius | 圆角 | 8 |
| arrowhead | solid / none | solid |

## figure
| 键 | 类型 | 说明 |
| --- | --- | --- |
| id | string | 唯一 id，决定输出文件名 `<id>.svg` |
| title | string | 图标题 |
| canvas | {width, height} | 画布像素，默认 1600×900 |
| orientation | string | 布局方向（left-to-right / top-to-bottom 等），红线须保留 |
| origin_node_count | int | 原图节点数（红线：不得增减节点），verify 据此核对 |
| stages | list | 阶段容器 {id,label,x,y,w,h}（x/y/w/h 归一化 0–1，左上角） |
| nodes | list | 节点（见下） |
| edges | list | 边 {id,from,to,type,label}（from/to 引用 node.id） |

## node
| 键 | 说明 |
| --- | --- |
| id | 唯一 id |
| label | 节点文字（可用英文便于渲染，中文原文进 source.quote） |
| shape | box / pill / ellipse / circle / diamond |
| x, y | 归一化中心点 (0–1) |
| w, h | 像素宽高（缺省取 style.node_width/height） |
| stage_id | 所属阶段 |
| asset_id | 对应资产 id（与 asset_map 关联） |
| fill | style.colors 的键（primary/secondary/accent/fill） |
| source | {file, line, quote} 原文逐字溯源 |

## asset_map 项
| 键 | 说明 |
| --- | --- |
| asset_id | 资产 id |
| asset_label | 资产名 |
| figure_id / stage_id / node_id | 所在图 / 阶段 / 节点 |
| position | {x, y} 归一化位置 |
| source | {file, line, quote} 原文溯源 |

## 红线核对清单
1. 每张 figure 的 `origin_node_count` == 原图实际节点数 == `nodes` 数量。
2. `edges` 只引用已存在的 node.id。
3. `asset_map` 覆盖所有节点引用的 asset_id。
4. 全部 figure 共用同一 `style`。
