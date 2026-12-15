#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
style_unify.py — G01「系列科研图风格统一」Skill 的脚本驱动层。

四子命令（README §3 约定）：
  scan     --case case.json --input <材料目录> --work <工作目录>
           → 零模型：抽素材（SVG 文本/形状、图片清单、文本文档预览），写 extracted.json、
             case_id.txt、contract.json。
  verify   --input <figure_model.json> --work <工作目录>
           → 零模型：校验结构 + 契约字段覆盖 + 节点数保留 + asset 映射完整 + style 完整。
  export   --input <figure_model.json> --work <工作目录> --output <输出目录>
           → 零模型：渲染统一风格可编辑 SVG + PNG 预览 + style.json + asset_to_stage.json，
             setdefault 补全 output_contract 全部字段，写 result.json。
  selftest --work <临时目录>
           → 用 demo mock 案例跑通 scan→verify→export 全链，断言契约全覆盖 + 产物真实生成。

渲染路线（真实、确定性、可编辑）：
  - SVG：纯 Python 字符串生成，文本用 <text>，图形用 <g id>/<rect>/<ellipse>/<path>，不转路径，
    保证“可编辑矢量源”。不依赖 matplotlib。
  - PNG 预览：matplotlib 按同一 figure_model 真渲染（字体缺 CJK 时诚实降级并在 uncertainty 记录）。
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from contract_utils import (load_case, ensure_fields, missing_fields, write_result,
                            finalize, okay, partial, PLACEHOLDER)

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass

# --------------------------------------------------------------------------- #
# 通用工具
# --------------------------------------------------------------------------- #
def _read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path


def _write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def _resolve(base, env, default):
    """取 --xx 参数，否则取环境变量，否则默认值。"""
    return base if base is not None else (os.environ.get(env) or default)


# 文本类材料后缀（可进包/可读），图片/矢量后缀
_TEXT_EXTS = {".md", ".txt", ".json", ".csv", ".tsv", ".yaml", ".yml", ".tex", ".html", ".css", ".py", ".sh", ".js"}
_IMG_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp", ".gif"}
_SVG_EXTS = {".svg", ".xml"}


# --------------------------------------------------------------------------- #
# SVG 文本抽取（scan 用，零模型）
# --------------------------------------------------------------------------- #
_SVG_TEXT_RE = re.compile(r"<text\b([^>]*)>(.*?)</text>", re.S | re.I)
_TAG_RE = re.compile(r"<[^>]+>")
_ATTR_RE = re.compile(r'([:\w-]+)\s*=\s*"([^"]*)"')


def _svg_texts(path):
    """抽取 SVG 里 <text> 内容与 x/y 坐标（近似）。返回 [{text,x,y}]。"""
    out = []
    try:
        raw = open(path, "r", encoding="utf-8", errors="replace").read()
    except OSError:
        return out
    for m in _SVG_TEXT_RE.finditer(raw):
        attrs, body = m.group(1), m.group(2)
        body = _TAG_RE.sub("", body)
        text = body.strip()
        if not text:
            continue
        amap = dict(_ATTR_RE.findall(attrs))
        x = amap.get("x", amap.get("data-x", ""))
        y = amap.get("y", amap.get("data-y", ""))
        out.append({"text": text, "x": x, "y": y})
    return out


# --------------------------------------------------------------------------- #
# scan
# --------------------------------------------------------------------------- #
def _cmd_scan(args):
    case_id, fields, case = load_case(args.case)
    work = args.work
    os.makedirs(work, exist_ok=True)
    _write_text(os.path.join(work, "case_id.txt"), case_id)
    _write_json(os.path.join(work, "contract.json"), {"case_id": case_id, "fields": fields})

    materials = []
    svg_texts = []
    images = []
    text_docs = []
    input_dir = args.input if args.input else os.path.dirname(args.case)

    for root, _dirs, files in os.walk(input_dir):
        for fn in sorted(files):
            fp = os.path.join(root, fn)
            ext = os.path.splitext(fn)[1].lower()
            rel = os.path.relpath(fp, input_dir)
            try:
                size = os.path.getsize(fp)
            except OSError:
                size = -1
            if ext in _SVG_EXTS:
                try:
                    n_shape = len(re.findall(r"<(rect|circle|ellipse|path|polygon|line)\b", open(fp, "r", encoding="utf-8", errors="replace").read(), re.I))
                except OSError:
                    n_shape = 0
                svg_texts.extend(_svg_texts(fp))
                materials.append({"file": rel, "type": "svg", "size": size,
                                  "shape_count": n_shape, "text_count": len(_svg_texts(fp))})
            elif ext in _IMG_EXTS:
                images.append({"file": rel, "type": "image", "size": size,
                               "note": "栅格图，需 Agent 视觉/OCR 提取节点与布局"})
                materials.append({"file": rel, "type": "image", "size": size})
            elif ext in _TEXT_EXTS:
                try:
                    preview = open(fp, "r", encoding="utf-8", errors="replace").read()[:800]
                except OSError:
                    preview = ""
                text_docs.append({"file": rel, "preview": preview})
                materials.append({"file": rel, "type": "text", "size": size, "preview": preview[:200]})

    extracted = {
        "case_id": case_id,
        "materials": materials,
        "svg_texts": svg_texts,
        "images": images,
        "text_docs": text_docs,
        "output_contract_fields": fields,
        "note": "scan 零模型：仅做确定性抽取。节点/阶段/布局方向的语义归并与科学内容保留由 Agent 依据原文完成并写入 figure_model.json。",
    }
    _write_json(os.path.join(work, "extracted.json"), extracted)
    print(json.dumps({"case_id": case_id, "materials": len(materials),
                      "svg_texts": len(svg_texts), "images": len(images),
                      "contract_fields": len(fields)}, ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- #
# 渲染：SVG（纯字符串，可编辑）
# --------------------------------------------------------------------------- #
_SVG_ESC = str.maketrans({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"})


def _esc(s):
    return str(s).translate(_SVG_ESC)


def _num(v, default):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _wrap(label, max_chars):
    label = str(label)
    if len(label) <= max_chars or max_chars < 2:
        return [label]
    if re.search(r"[A-Za-z]", label):
        words = label.split()
        lines, cur = [], ""
        for w in words:
            if not cur:
                cur = w
            elif len(cur) + 1 + len(w) <= max_chars:
                cur += " " + w
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines
    return [label[i:i + max_chars] for i in range(0, len(label), max_chars)]


def _box_exit(cx, cy, w, h, tx, ty):
    dx = tx - cx
    dy = ty - cy
    hw, hh = w / 2.0, h / 2.0
    if dx == 0 and dy == 0:
        return cx, cy
    tx_ = hw / abs(dx) if dx else float("inf")
    ty_ = hh / abs(dy) if dy else float("inf")
    t = min(tx_, ty_)
    return cx + dx * t, cy + dy * t


def _node_geom(node, style, W, H):
    cx = _num(node.get("x"), 0.5) * W
    cy = _num(node.get("y"), 0.5) * H
    w = _num(node.get("w"), style.get("node_width", 120))
    h = _num(node.get("h"), style.get("node_height", 52))
    return cx, cy, w, h


def _fill(node, style, colors):
    key = node.get("fill", "fill")
    return colors.get(key, colors.get("fill", "#EDF3FB"))


def _stroke(style, colors):
    return colors.get("stroke", style.get("stroke", "#2C6FBB"))


def _shape_svg(cx, cy, w, h, shape, fill, stroke, lw, rx):
    if shape == "ellipse":
        return (f'<ellipse cx="{cx:.2f}" cy="{cy:.2f}" rx="{w/2:.2f}" ry="{h/2:.2f}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="{lw}"/>')
    if shape == "circle":
        r = min(w, h) / 2.0
        return (f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="{lw}"/>')
    if shape == "diamond":
        pts = f"{cx:.2f},{cy-h/2:.2f} {cx+w/2:.2f},{cy:.2f} {cx:.2f},{cy+h/2:.2f} {cx-w/2:.2f},{cy:.2f}"
        return f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="{lw}"/>'
    # box / pill / 默认
    rr = h / 2.0 if shape == "pill" else rx
    return (f'<rect x="{cx-w/2:.2f}" y="{cy-h/2:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{rr:.2f}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{lw}"/>')


def render_figure_svg(fig, style, defs_id=0):
    """渲染单个 figure → SVG 字符串（可编辑）。"""
    colors = style.get("colors", {})
    W = _num((fig.get("canvas") or {}).get("width"), 1600)
    H = _num((fig.get("canvas") or {}).get("height"), 900)
    font = style.get("font_family", "DejaVu Sans")
    fs = _num(style.get("font_size_base"), 14)
    ts = _num(style.get("title_size"), 20)
    ls = _num(style.get("label_size"), 11)
    lw = _num(style.get("line_width"), 2.0)
    rx = _num(style.get("corner_radius"), 8)
    text_col = colors.get("text", "#1A1A1A")
    edge_col = colors.get("edge", "#5B5B5B")
    bg = colors.get("background", "#FFFFFF")

    gid = fig.get("id", "figure")
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">']
    parts.append(f'<rect width="{W}" height="{H}" fill="{bg}"/>')
    parts.append(f'<title>{_esc(fig.get("title", gid))}</title>')
    parts.append(f'<g id="{_esc(gid)}" data-orientation="{_esc(fig.get("orientation", ""))}">')

    # 标题
    if fig.get("title"):
        parts.append(f'<text x="{W/2:.2f}" y="{ts+8:.2f}" text-anchor="middle" '
                     f'font-family="{_esc(font)}" font-size="{ts}" font-weight="bold" fill="{text_col}">{_esc(fig["title"])}</text>')

    # 阶段容器（虚线框）
    for st in fig.get("stages", []):
        x, y = _num(st.get("x"), 0) * W, _num(st.get("y"), 0) * H
        w, h = _num(st.get("w"), 0.3) * W, _num(st.get("h"), 0.3) * H
        parts.append(f'<g id="{_esc("stage_" + str(st.get("id", "")))}">')
        parts.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" '
                     f'fill="none" stroke="{edge_col}" stroke-width="1" stroke-dasharray="6,4" rx="{rx:.2f}"/>')
        if st.get("label"):
            parts.append(f'<text x="{x+8:.2f}" y="{y+ls+4:.2f}" text-anchor="start" '
                         f'font-family="{_esc(font)}" font-size="{ls}" font-weight="bold" fill="{edge_col}">{_esc(st["label"])}</text>')
        parts.append("</g>")

    # 边（箭头）
    nodes = fig.get("nodes", [])
    ngeom = {n.get("id"): _node_geom(n, style, W, H) for n in nodes}
    if fig.get("edges"):
        arrow = style.get("arrowhead", "solid")
        parts.append("<defs>")
        parts.append(f'<marker id="arrow-{defs_id}" viewBox="0 0 10 10" refX="9" refY="5" '
                     f'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                     f'<path d="M 0 0 L 10 5 L 0 10 z" fill="{edge_col}"/></marker>')
        parts.append("</defs>")
        for e in fig["edges"]:
            a = ngeom.get(e.get("from"))
            b = ngeom.get(e.get("to"))
            if not a or not b:
                continue
            ax, ay, aw, ah = a
            bx, by, bw, bh = b
            x1, y1 = _box_exit(ax, ay, aw, ah, bx, by)
            x2, y2 = _box_exit(bx, by, bw, bh, ax, ay)
            m = ' marker-end="url(#arrow-%d)"' % defs_id if arrow != "none" else ""
            parts.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
                         f'stroke="{edge_col}" stroke-width="{lw}"{m}/>')
            if e.get("label"):
                mx, my = (x1 + x2) / 2, (y1 + y2) / 2
                parts.append(f'<text x="{mx:.2f}" y="{my-4:.2f}" text-anchor="middle" '
                             f'font-family="{_esc(font)}" font-size="{ls}" fill="{edge_col}">{_esc(e["label"])}</text>')

    # 节点 + 文字
    for n in nodes:
        cx, cy, w, h = ngeom.get(n.get("id"), (0, 0, 0, 0))
        shape = n.get("shape", "box")
        fill = _fill(n, style, colors)
        stroke = _stroke(style, colors)
        parts.append(f'<g id="{_esc("node_" + str(n.get("id", "")))}">')
        parts.append(_shape_svg(cx, cy, w, h, shape, fill, stroke, lw, rx))
        label = n.get("label", "")
        maxc = max(2, int(w / (fs * 0.62)))
        lines = n.get("label_lines") or _wrap(label, maxc)
        ly = cy - (len(lines) - 1) * fs / 2 + fs * 0.35
        for ln in lines:
            parts.append(f'<text x="{cx:.2f}" y="{ly:.2f}" text-anchor="middle" '
                         f'font-family="{_esc(font)}" font-size="{fs}" fill="{text_col}">{_esc(ln)}</text>')
            ly += fs
        parts.append("</g>")

    parts.append("</g>")
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


# --------------------------------------------------------------------------- #
# 渲染：PNG 预览（matplotlib，真实渲染，惰性导入）
# --------------------------------------------------------------------------- #
def _hex_rgb(h):
    h = str(h).lstrip("#")
    if len(h) != 6:
        return (0.7, 0.7, 0.7)
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def render_figure_png(fig, style, out_path):
    """matplotlib 真渲染 PNG 预览。返回 (ok, note)。"""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import FancyBboxPatch, Ellipse, Polygon as MplPoly, FancyArrowPatch
        colors = style.get("colors", {})
        W = _num((fig.get("canvas") or {}).get("width"), 1600)
        H = _num((fig.get("canvas") or {}).get("height"), 900)
        fs = _num(style.get("font_size_base"), 14) * 1.6
        ts = _num(style.get("title_size"), 20) * 1.6
        ls = _num(style.get("label_size"), 11) * 1.6
        lw = _num(style.get("line_width"), 2.0)
        edge = _hex_rgb(colors.get("edge", "#5B5B5B"))
        text_c = _hex_rgb(colors.get("text", "#1A1A1A"))

        dpi = 100
        figp, ax = plt.subplots(figsize=(W / dpi, H / dpi), dpi=dpi)
        ax.set_xlim(0, W)
        ax.set_ylim(H, 0)  # SVG y 向下
        ax.axis("off")

        for st in fig.get("stages", []):
            x, y = _num(st.get("x"), 0) * W, _num(st.get("y"), 0) * H
            w, h = _num(st.get("w"), 0.3) * W, _num(st.get("h"), 0.3) * H
            ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=6",
                                        fill=False, edgecolor=edge, linestyle="--", linewidth=1))
            if st.get("label"):
                ax.text(x + 6, y + ls + 2, st["label"], fontsize=ls, color=edge, va="top", ha="left", weight="bold")

        nodes = fig.get("nodes", [])
        ngeom = {n.get("id"): _node_geom(n, style, W, H) for n in nodes}
        for e in fig.get("edges", []):
            a, b = ngeom.get(e.get("from")), ngeom.get(e.get("to"))
            if not a or not b:
                continue
            ax_, ay_, aw_, ah_ = a
            bx_, by_, bw_, bh_ = b
            x1, y1 = _box_exit(ax_, ay_, aw_, ah_, bx_, by_)
            x2, y2 = _box_exit(bx_, by_, bw_, bh_, ax_, ay_)
            ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                                         mutation_scale=14, color=edge, linewidth=lw))
            if e.get("label"):
                ax.text((x1 + x2) / 2, (y1 + y2) / 2 - 4, e["label"], fontsize=ls,
                        color=edge, ha="center", va="bottom")

        for n in nodes:
            cx, cy, w, h = ngeom.get(n.get("id"), (0, 0, 0, 0))
            shape = n.get("shape", "box")
            fill = _hex_rgb(_fill(n, style, colors))
            stroke = _hex_rgb(_stroke(style, colors))
            if shape == "ellipse":
                ax.add_patch(Ellipse((cx, cy), w, h, facecolor=fill, edgecolor=stroke, linewidth=lw))
            elif shape == "circle":
                ax.add_patch(Ellipse((cx, cy), min(w, h), min(w, h), facecolor=fill, edgecolor=stroke, linewidth=lw))
            elif shape == "diamond":
                pts = [(cx, cy - h / 2), (cx + w / 2, cy), (cx, cy + h / 2), (cx - w / 2, cy)]
                ax.add_patch(MplPoly(pts, closed=True, facecolor=fill, edgecolor=stroke, linewidth=lw))
            else:
                ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h,
                                            boxstyle="round,pad=0,rounding_size=8",
                                            facecolor=fill, edgecolor=stroke, linewidth=lw))
            label = str(n.get("label", ""))
            maxc = max(2, int(w / (fs * 0.62)))
            lines = n.get("label_lines") or _wrap(label, maxc)
            ly = cy - (len(lines) - 1) * fs / 2 + fs * 0.3
            for ln in lines:
                ax.text(cx, ly, ln, fontsize=fs, color=text_c, ha="center", va="center")
                ly += fs

        if fig.get("title"):
            ax.text(W / 2, ts + 4, fig["title"], fontsize=ts, color=text_c, ha="center", va="top", weight="bold")

        figp.savefig(out_path, dpi=dpi, facecolor=_hex_rgb(colors.get("background", "#FFFFFF")))
        plt.close(figp)
        return True, ""
    except Exception as exc:  # noqa: BLE001
        return False, f"PNG 渲染失败: {exc}"


# --------------------------------------------------------------------------- #
# verify
# --------------------------------------------------------------------------- #
def _artifacts(model):
    """导出产物的确定性预览（不落盘），verify 与 export 共用，避免契约判断漂移。"""
    style = model.get("style") or {}
    svg_files = [f"{fig.get('id') or 'figure'}.svg" for fig in model.get("figures", [])]
    png_files = [f"{fig.get('id') or 'figure'}.png" for fig in model.get("figures", [])]
    asset_map = model.get("asset_map", [])
    style_path = model.get("style_config_path") or "style.json"
    summary = (f"统一 {len(model.get('figures', []))} 张图为统一风格可编辑 SVG "
               f"（style={style.get('name', 'series-unified')}），产出 {len(svg_files)} 个 SVG、"
               f"{len(png_files)} 个 PNG 预览，映射 {len(asset_map)} 个资产到阶段。")
    return {
        "svg_files": svg_files,
        "png_files": png_files,
        "style_config": style,
        "style_config_path": style_path,
        "asset_map": asset_map,
        "asset_map_dict": {am.get("asset_id", str(i)): am for i, am in enumerate(asset_map)},
        "summary": summary,
    }


def _verify(model, contract):
    failures, warnings = [], []
    fields = contract.get("fields", [])
    derived = _derive_contract_fields(model, _artifacts(model))
    missing = missing_fields(derived, fields)
    for m in missing:
        failures.append(f"契约字段缺失/为空: {m}")

    if "style" not in model or not isinstance(model.get("style"), dict):
        failures.append("style 配置缺失")
    else:
        st = model["style"]
        for k in ("colors", "font_family", "font_size_base", "line_width"):
            if not st.get(k):
                failures.append(f"style 缺少 {k}")

    if not model.get("figures"):
        failures.append("figures 为空，无任何图")

    asset_map = model.get("asset_map", [])
    for fig in model.get("figures", []):
        fid = fig.get("id", "")
        if not fig.get("orientation"):
            warnings.append(f"figure {fid} 未标注 orientation（布局方向）")
        nodes = fig.get("nodes", [])
        origin = fig.get("origin_node_count")
        if origin is not None and isinstance(origin, int):
            if len(nodes) != origin:
                failures.append(f"figure {fid} 节点数 {len(nodes)} != 原图节点数 {origin}（红线：保留节点数）")
        seen = set()
        for n in nodes:
            nid = n.get("id")
            if not nid or nid in seen:
                failures.append(f"figure {fid} 节点 id 缺失或重复: {nid}")
            seen.add(nid)
            if not n.get("label"):
                warnings.append(f"figure {fid} 节点 {nid} 缺少 label")
        for e in fig.get("edges", []):
            if e.get("from") not in seen or e.get("to") not in seen:
                failures.append(f"figure {fid} 边引用了不存在的节点: {e}")

    asset_ids_used = set()
    for fig in model.get("figures", []):
        for n in fig.get("nodes", []):
            if n.get("asset_id"):
                asset_ids_used.add(n["asset_id"])
    mapped = set()
    for am in asset_map:
        if not am.get("asset_id"):
            failures.append("asset_map 项缺少 asset_id")
        else:
            mapped.add(am["asset_id"])
        if not am.get("figure_id") or not am.get("stage_id"):
            failures.append(f"asset {am.get('asset_id')} 未映射到 figure/stage")
        if not am.get("source") or not am["source"].get("quote"):
            warnings.append(f"asset {am.get('asset_id')} 缺少溯源 quote")
    unmapped = asset_ids_used - mapped
    if unmapped:
        failures.append(f"asset_to_stage 映射遗漏: {sorted(unmapped)}")

    return len(failures), len(warnings), failures, warnings


def _cmd_verify(args):
    model = _read_json(args.input)
    contract = _read_json(os.path.join(args.work, "contract.json"))
    fail, warn, failures, warnings = _verify(model, contract)
    print(json.dumps({"fail_count": fail, "warn_count": warn,
                      "failures": failures, "warnings": warnings}, ensure_ascii=False))
    return 1 if fail else 0


# --------------------------------------------------------------------------- #
# export
# --------------------------------------------------------------------------- #
_INTERNAL = {"style", "figures", "asset_map", "style_config_path", "origin_node_count"}


def _derive_contract_fields(model, artifacts):
    """Agent 显式写的顶层契约字段优先；否则用语义兜底。结构键不进结果。"""
    d = {}
    for k, v in model.items():
        if k not in _INTERNAL and k not in ("case_id",):
            d[k] = v
    # 语义兜底（稳定键名，SKILL.md 文档化，供 Agent 对齐 output_contract）
    d.setdefault("figures", artifacts["svg_files"])
    d.setdefault("svg_files", artifacts["svg_files"])
    d.setdefault("png_previews", artifacts["png_files"])
    d.setdefault("style_config", artifacts["style_config"])
    d.setdefault("style_config_path", artifacts["style_config_path"])
    d.setdefault("asset_to_stage_mapping", artifacts["asset_map"])
    d.setdefault("asset_map", artifacts["asset_map"])
    d.setdefault("summary", artifacts["summary"])
    return d


def _cmd_export(args):
    model = _read_json(args.input)
    contract = _read_json(os.path.join(args.work, "contract.json"))
    out = args.output
    os.makedirs(out, exist_ok=True)

    style = model.get("style") or {}
    artifacts = _artifacts(model)
    svg_files, png_files = [], []
    for fig in model.get("figures", []):
        gid = fig.get("id") or "figure"
        svg_name = f"{gid}.svg"
        _write_text(os.path.join(out, svg_name), render_figure_svg(fig, style, defs_id=len(svg_files)))
        svg_files.append(svg_name)
        png_name = f"{gid}.png"
        ok, note = render_figure_png(fig, style, os.path.join(out, png_name))
        if ok:
            png_files.append(png_name)
        else:
            partial(model, note)

    # style 配置（可复用）
    style_path = model.get("style_config_path") or "style.json"
    _write_json(os.path.join(out, style_path), style)

    # asset-to-stage 映射（列表 + 字典两种形态，便于对齐不同契约字段）
    asset_map = model.get("asset_map", [])
    _write_json(os.path.join(out, "asset_to_stage.json"), asset_map)

    artifacts = _artifacts(model)
    derived = _derive_contract_fields(model, artifacts)
    result = dict(model.get("result", {}))  # Agent 可额外注入
    result.update(derived)
    result["case_id"] = contract.get("case_id", "")
    result["sources"] = model.get("sources", []) or _collect_sources(model)
    result["uncertainty"] = list(model.get("uncertainty", []))
    if not result.get("status"):
        result["status"] = "partial" if model.get("uncertainty") else "ok"

    finalize(result, (contract.get("case_id", ""), contract.get("fields", [])), out)
    print(json.dumps({"svg_files": svg_files, "png_files": png_files,
                      "asset_mapped": len(asset_map), "result": os.path.join(out, "result.json")},
                     ensure_ascii=False))
    return 0


def _collect_sources(model):
    src = set()
    for am in model.get("asset_map", []):
        s = am.get("source") or {}
        if s.get("file"):
            src.add(f"{s['file']}" + (f":{s['line']}" if s.get("line") else ""))
    for fig in model.get("figures", []):
        for n in fig.get("nodes", []):
            s = n.get("source") or {}
            if s.get("file"):
                src.add(f"{s['file']}" + (f":{s['line']}" if s.get("line") else ""))
    return sorted(src)


# --------------------------------------------------------------------------- #
# selftest
# --------------------------------------------------------------------------- #
def _selftest(args):
    work = args.work
    os.makedirs(work, exist_ok=True)
    out = os.path.join(work, "output")
    case_dir = os.path.join(work, "mock_case")
    os.makedirs(os.path.join(case_dir, "materials"), exist_ok=True)

    # demo mock 案例（自建，含机制图 SVG 素材 + 文字描述）
    case = {
        "case_id": "demo-style-c6011c12",
        "output_contract": ["figures", "png_previews", "style_config", "asset_to_stage_mapping", "summary"],
        "input": {"description": "两张机制图需要统一风格"},
    }
    _write_json(os.path.join(case_dir, "case.json"), case)
    _write_text(os.path.join(case_dir, "materials", "fig1.md"),
                "fig1 机制总览：EGFR 受体被配体激活(A1)，磷酸化下游 AKT(A2)。方向从左到右。\n"
                "A1: EGFR 受体图标；A2: AKT 激酶图标。\n")
    _write_text(os.path.join(case_dir, "materials", "fig1.svg"),
                '<svg width="800" height="500"><text x="100" y="250">EGFR</text>'
                '<text x="600" y="250">AKT</text><rect x="80" y="220" width="120" height="60"/></svg>')

    # scan
    scan_args = argparse.Namespace(case=os.path.join(case_dir, "case.json"),
                                   input=os.path.join(case_dir, "materials"), work=work)
    assert _cmd_scan(scan_args) == 0, "scan 失败"

    # 模拟 Agent 写 figure_model.json（selftest 无模型，直接构造）
    style = {
        "name": "series-unified",
        "colors": {"primary": "#2C6FBB", "secondary": "#E8A33D", "accent": "#4CAF50",
                   "text": "#1A1A1A", "edge": "#5B5B5B", "background": "#FFFFFF", "fill": "#EDF3FB"},
        "font_family": "DejaVu Sans",
        "font_size_base": 16, "title_size": 22, "label_size": 12,
        "line_width": 2.0, "node_width": 130, "node_height": 56,
        "corner_radius": 8, "arrowhead": "solid",
    }
    model = {
        "case_id": "demo-style-c6011c12",
        "style": style,
        "figures": [
            {"id": "fig_mechanism", "title": "EGFR-AKT signaling",
             "canvas": {"width": 1600, "height": 900}, "orientation": "left-to-right",
             "origin_node_count": 2,
             "stages": [{"id": "s1", "label": "Input", "x": 0.05, "y": 0.08, "w": 0.42, "h": 0.84},
                        {"id": "s2", "label": "Output", "x": 0.53, "y": 0.08, "w": 0.42, "h": 0.84}],
             "nodes": [
                 {"id": "n1", "label": "EGFR", "shape": "box", "x": 0.18, "y": 0.45, "w": 130, "h": 56,
                  "stage_id": "s1", "asset_id": "A1", "fill": "primary",
                  "source": {"file": "materials/fig1.md", "line": 1, "quote": "EGFR 受体被配体激活(A1)"}},
                 {"id": "n2", "label": "AKT", "shape": "box", "x": 0.72, "y": 0.45, "w": 130, "h": 56,
                  "stage_id": "s2", "asset_id": "A2", "fill": "secondary",
                  "source": {"file": "materials/fig1.md", "line": 1, "quote": "磷酸化下游 AKT(A2)"}},
             ],
             "edges": [{"id": "e1", "from": "n1", "to": "n2", "type": "activate", "label": "P"}]},
        ],
        "asset_map": [
            {"asset_id": "A1", "asset_label": "EGFR receptor", "figure_id": "fig_mechanism",
             "stage_id": "s1", "node_id": "n1", "position": {"x": 0.18, "y": 0.45},
             "source": {"file": "materials/fig1.md", "line": 2, "quote": "A1: EGFR 受体图标"}},
            {"asset_id": "A2", "asset_label": "AKT kinase", "figure_id": "fig_mechanism",
             "stage_id": "s2", "node_id": "n2", "position": {"x": 0.72, "y": 0.45},
             "source": {"file": "materials/fig1.md", "line": 2, "quote": "A2: AKT 激酶图标"}},
        ],
        "sources": ["materials/fig1.md:1"],
        "uncertainty": [],
    }
    model_path = _write_json(os.path.join(work, "figure_model.json"), model)

    # verify
    ver_args = argparse.Namespace(input=model_path, work=work)
    assert _cmd_verify(ver_args) == 0, "verify 失败"

    # export
    exp_args = argparse.Namespace(input=model_path, work=work, output=out)
    assert _cmd_export(exp_args) == 0, "export 失败"

    # 断言产物
    result = _read_json(os.path.join(out, "result.json"))
    assert result.get("status") in ("ok", "partial"), "result status 异常"
    assert result["case_id"] == "demo-style-c6011c12"
    for f in case["output_contract"]:
        assert result.get(f) not in (None, "", [], {}), f"契约字段 {f} 未覆盖"
    assert os.path.exists(os.path.join(out, "fig_mechanism.svg")), "SVG 未产出"
    assert os.path.exists(os.path.join(out, "style.json")), "style.json 未产出"
    assert os.path.exists(os.path.join(out, "asset_to_stage.json")), "asset_to_stage 未产出"
    svg = open(os.path.join(out, "fig_mechanism.svg"), "r", encoding="utf-8").read()
    assert "<text" in svg and "EGFR" in svg and "AKT" in svg, "SVG 文本层缺失"

    print(json.dumps({"selftest": "PASS", "contract_fields": case["output_contract"],
                      "files": sorted(os.listdir(out))}, ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main(argv):
    ap = argparse.ArgumentParser(description="G01 系列风格统一脚本")
    sub = ap.add_subparsers(dest="cmd", required=True)

    for name in ("scan", "verify", "export", "selftest"):
        sp = sub.add_parser(name)
        if name in ("scan", "verify", "export"):
            sp.add_argument("--case", default=None)
            sp.add_argument("--input", default=None)
            sp.add_argument("--work", default=None)
            sp.add_argument("--output", default=None)
            sp.add_argument("--skill-dir", default=None)
        else:
            sp.add_argument("--work", default=None)
            sp.add_argument("--skill-dir", default=None)

    args = ap.parse_args(argv)
    if args.cmd in ("scan", "verify", "export", "selftest"):
        args.work = _resolve(getattr(args, "work", None), "WORK_DIR", os.path.join(HERE, "..", "..", "work"))
        args.output = _resolve(getattr(args, "output", None), "OUT_DIR", os.path.join(HERE, "..", "..", "output"))
        args.case = getattr(args, "case", None) or os.environ.get("CASE_PATH")
        args.input = getattr(args, "input", None) or os.environ.get("MATERIAL_DIR")

    if args.cmd == "scan":
        if not args.case:
            print("scan 需要 --case", file=sys.stderr)
            return 2
        return _cmd_scan(args)
    if args.cmd == "verify":
        if not args.input:
            print("verify 需要 --input", file=sys.stderr)
            return 2
        return _cmd_verify(args)
    if args.cmd == "export":
        if not args.input:
            print("export 需要 --input", file=sys.stderr)
            return 2
        return _cmd_export(args)
    if args.cmd == "selftest":
        return _selftest(args)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
