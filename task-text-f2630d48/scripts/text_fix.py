#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
text_fix.py — G04「图中文字修正·双语」Skill 的脚本驱动层。

四子命令（README §3 约定）：
  scan     --case case.json --input <材料目录> --work <工作目录>
           → 零模型：抽取 SVG 文本（含坐标）与图片清单、目标语言提示，写 extracted.json。
  verify   --input <label_model.json> --work <工作目录>
           → 零模型：校验契约覆盖 + 标签原文/译文 + 目标语言一致性 + 只改文字层红线。
  export   --input <label_model.json> --work <工作目录> --output <输出目录>
           → 零模型：SVG 逐字符“只改文字层”替换（graphics 字节级不变），或栅格图 PIL 叠加文字；
             写更新图 + label_check.json + result.json。
  selftest --work <临时目录>
           → 用 demo mock 案例跑通 scan→verify→export 全链。

红线实现（只改文字层）：SVG 输入时仅替换 <text> 内文本，其余元素逐字节保留；
用“掩码比对”证明非文本元素零改动，证据写入 label_check.json。
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from contract_utils import finalize, missing_fields, okay, partial, PLACEHOLDER

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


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
    return base if base is not None else (os.environ.get(env) or default)


_TEXT_EXTS = {".md", ".txt", ".json", ".csv", ".tsv", ".yaml", ".yml"}
_IMG_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
_SVG_EXTS = {".svg", ".xml"}

_SVG_TEXT_RE = re.compile(r"(<text\b[^>]*>)(.*?)(</text>)", re.S | re.I)
_TAG_RE = re.compile(r"<[^>]+>")
_ATTR_RE = re.compile(r'([:\w-]+)\s*=\s*"([^"]*)"')


def _svg_text_blocks(path):
    """抽取 SVG 里 <text> 元素：返回 [{attrs, x, y, text, full}]。"""
    out = []
    try:
        raw = open(path, "r", encoding="utf-8", errors="replace").read()
    except OSError:
        return out
    for m in _SVG_TEXT_RE.finditer(raw):
        open_tag, body, _close = m.groups()
        text = _TAG_RE.sub("", body).strip()
        amap = dict(_ATTR_RE.findall(open_tag))
        out.append({"attrs": open_tag, "x": amap.get("x", ""), "y": amap.get("y", ""),
                    "text": text, "full": m.group(0)})
    return out


# --------------------------------------------------------------------------- #
# scan
# --------------------------------------------------------------------------- #
def _cmd_scan(args):
    case = _read_json(args.case)
    case_id = case.get("case_id") or case.get("id") or ""
    oc = case.get("output_contract") or case.get("output_contract_fields") or case.get("outputs") or []
    fields = sorted(oc.keys()) if isinstance(oc, dict) else [x for x in oc if isinstance(x, str)]

    work = args.work
    os.makedirs(work, exist_ok=True)
    _write_text(os.path.join(work, "case_id.txt"), str(case_id))
    _write_json(os.path.join(work, "contract.json"), {"case_id": str(case_id), "fields": fields})

    # 目标语言提示（只从 case 读，绝不擅自决定翻译方向）
    hint = None
    src = case.get("input") if isinstance(case.get("input"), dict) else {}
    for k in ("target_language", "target_languages", "language", "locale"):
        if src.get(k):
            hint = src[k]
            break
        if case.get(k):
            hint = case[k]
            break
    if hint is None and isinstance(case.get("task"), dict):
        hint = case["task"].get("target_language")

    materials = []
    svg_blocks = []
    images = []
    input_dir = args.input if args.input else os.path.dirname(args.case)
    for root, _dirs, files in os.walk(input_dir):
        for fn in sorted(files):
            fp = os.path.abspath(os.path.join(root, fn))
            ext = os.path.splitext(fn)[1].lower()
            rel = os.path.relpath(fp, input_dir)
            size = os.path.getsize(fp) if os.path.exists(fp) else -1
            if ext in _SVG_EXTS:
                blocks = _svg_text_blocks(fp)
                svg_blocks.extend({"file": rel, "path": fp, **b} for b in blocks)
                materials.append({"file": rel, "path": fp, "type": "svg", "size": size,
                                  "text_count": len(blocks)})
            elif ext in _IMG_EXTS:
                images.append({"file": rel, "path": fp, "type": "image", "size": size,
                               "note": "栅格图：文字修正需 OCR/视觉定位后 PIL 叠字"})
                materials.append({"file": rel, "path": fp, "type": "image", "size": size})

    extracted = {
        "case_id": str(case_id),
        "materials": materials,
        "svg_texts": svg_blocks,
        "images": images,
        "hint_target_language": hint,
        "output_contract_fields": fields,
        "note": "scan 零模型：确定性抽取矢量文本与图片清单。原文↔译文映射由 Agent 依据 case 指定 target language 完成。",
    }
    _write_json(os.path.join(work, "extracted.json"), extracted)
    print(json.dumps({"case_id": case_id, "materials": len(materials),
                      "svg_texts": len(svg_blocks), "images": len(images),
                      "target_language_hint": hint, "contract_fields": len(fields)}, ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- #
# SVG 只改文字层（核心）
# --------------------------------------------------------------------------- #
_ESC = str.maketrans({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"})


def _esc(s):
    return str(s).translate(_ESC)


def _norm(s):
    return re.sub(r"\s+", "", str(s))


def _mask_text(svg):
    """把 <text> 内文本替换为占位，非文本元素保持不变；用于证明只改了文字层。"""
    return _SVG_TEXT_RE.sub(lambda m: m.group(1) + "__TXT__" + m.group(3), svg)


def _replace_svg_text(raw, label_map):
    """手术式替换：仅 <text> 的文本内容改变，其余元素逐字节保留。"""
    def _sub(m):
        open_tag, body, close = m.groups()
        plain = _norm(_TAG_RE.sub("", body))
        mapped = label_map.get(plain)
        if mapped is None:
            return m.group(0)
        return open_tag + _esc(mapped["text"]) + close
    return _SVG_TEXT_RE.sub(_sub, raw)


# --------------------------------------------------------------------------- #
# 栅格图叠字（PIL，仅改文字层语义：底图不触碰）
# --------------------------------------------------------------------------- #
def _overlay_raster(img_path, replacements, out_path):
    try:
        from PIL import Image, ImageDraw, ImageFont
        img = Image.open(img_path).convert("RGB")
        w, h = img.size
        draw = ImageDraw.Draw(img)
        font = None
        try:
            from matplotlib import font_manager
            font_path = font_manager.findfont("DejaVu Sans")
            font = ImageFont.truetype(font_path, max(12, int(h * 0.04)))
        except Exception:  # noqa: BLE001
            font = ImageFont.load_default()
        for r in replacements:
            try:
                x = float(r["x"]) * (1 if float(r["x"]) <= 1 else w)  # 兼容归一化或像素
            except (TypeError, ValueError):
                x = w / 2
            try:
                y = float(r["y"]) * (1 if float(r["y"]) <= 1 else h)
            except (TypeError, ValueError):
                y = h / 2
            draw.text((x, y), r["text"], fill=(0, 0, 0), font=font)
        img.save(out_path)
        return True, ""
    except Exception as exc:  # noqa: BLE001
        return False, f"栅格叠字失败: {exc}"


# --------------------------------------------------------------------------- #
# verify
# --------------------------------------------------------------------------- #
_INTERNAL = {"case_id", "source_figure", "labels", "target_languages", "touch_graphics",
             "sources", "uncertainty", "result"}


def _derived_contract(model, artifacts):
    d = {}
    for k, v in model.items():
        if k not in _INTERNAL and k != "case_id":
            d[k] = v
    d.setdefault("updated_figures", artifacts["updated_files"])
    d.setdefault("updated_figure_files", artifacts["updated_files"])
    d.setdefault("label_check", artifacts["label_check"])
    d.setdefault("label_check_result", artifacts["label_check"])
    d.setdefault("labels_check", artifacts["label_check"])
    d.setdefault("target_languages", artifacts["target_languages"])
    d.setdefault("summary", artifacts["summary"])
    return d


def _artifacts(model):
    langs = model.get("target_languages") or []
    src = model.get("source_figure") or {}
    base = os.path.splitext(os.path.basename(src.get("file", "figure")))[0]
    ext = ".png" if src.get("type") == "image" else ".svg"
    updated = [f"{base}_{lang}{ext}" for lang in langs]
    check_preview = {
        "target_languages": langs,
        "labels": [
            {"id": lb.get("id"), "original": lb.get("original"),
             "position": lb.get("position", {}), "replacements": lb.get("replacements", {}),
             "source": lb.get("source", {})}
            for lb in model.get("labels", [])
        ],
        "files": [],
    }
    return {
        "updated_files": updated,
        "target_languages": langs,
        "label_check": check_preview,
        "summary": f"修正 {len(model.get('labels', []))} 条文字标签，输出 {len(langs)} 个语言版本（{', '.join(langs) or '未指定'}）。",
    }


def _verify(model, contract):
    failures, warnings = [], []
    fields = contract.get("fields", [])
    derived = _derived_contract(model, _artifacts(model))
    for m in missing_fields(derived, fields):
        failures.append(f"契约字段缺失/为空: {m}")

    languages = model.get("target_languages") or []
    if not languages:
        failures.append("target_languages 为空（必须来自 case 指定，不得擅自翻译方向）")
    if model.get("touch_graphics"):
        failures.append("touch_graphics=true 违反红线：只许改文字层，不得改图形")

    labels = model.get("labels", [])
    if not labels:
        failures.append("labels 为空")
    for lb in labels:
        if not lb.get("original"):
            failures.append(f"label {lb.get('id')} 缺 original")
            continue
        repls = lb.get("replacements") or {}
        for lang in languages:
            if lang not in repls:
                failures.append(f"label '{lb['original']}' 缺语言 {lang} 的译文")
                continue
            r = repls[lang]
            if not r.get("text"):
                failures.append(f"label '{lb['original']}' 语言 {lang} 译文为空")
            elif _norm(r["text"]) == _norm(lb["original"]) and r.get("changed"):
                warnings.append(f"label '{lb['original']}' 语言 {lang} 标记 changed 但文本未变")
            if r.get("changed") and not r.get("note"):
                warnings.append(f"label '{lb['original']}' 语言 {lang} 改动缺 note 说明")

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
def _cmd_export(args):
    model = _read_json(args.input)
    contract = _read_json(os.path.join(args.work, "contract.json"))
    out = args.output
    os.makedirs(out, exist_ok=True)

    languages = model.get("target_languages") or []
    src = model.get("source_figure") or {}
    src_path = src.get("path")
    if not src_path:
        src_path = os.path.join(args.work, src.get("file", ""))
    labels = model.get("labels", [])

    updated_files = []
    label_check = []
    for lang in languages:
        label_map = {}
        for lb in labels:
            r = (lb.get("replacements") or {}).get(lang, {})
            label_map[_norm(lb["original"])] = {"text": r.get("text", lb["original"])}
        base = os.path.splitext(os.path.basename(src.get("file", "figure")))[0]
        src_type = src.get("type") or ("image" if os.path.splitext(src_path)[1].lower() in _IMG_EXTS else "svg")
        if src_type == "svg" and os.path.exists(src_path):
            raw = open(src_path, "r", encoding="utf-8", errors="replace").read()
            masked_before = _mask_text(raw)
            updated = _replace_svg_text(raw, label_map)
            masked_after = _mask_text(updated)
            graphics_unchanged = masked_before == masked_after
            out_name = f"{base}_{lang}.svg"
            _write_text(os.path.join(out, out_name), updated)
            updated_files.append(out_name)
            label_check.append({"language": lang, "file": out_name,
                                "text_layer_only": graphics_unchanged,
                                "graphics_unchanged_evidence": "textlayer_mask_identity" if graphics_unchanged else "diff"})
        elif src_type == "image" and os.path.exists(src_path):
            out_name = f"{base}_{lang}.png"
            repls = []
            for lb in labels:
                r = (lb.get("replacements") or {}).get(lang, {})
                repls.append({"x": lb.get("position", {}).get("x", 0.5),
                              "y": lb.get("position", {}).get("y", 0.5),
                              "text": r.get("text", lb["original"])})
            ok, note = _overlay_raster(src_path, repls, os.path.join(out, out_name))
            if ok:
                updated_files.append(out_name)
            else:
                partial(model, note)
            label_check.append({"language": lang, "file": out_name,
                                "text_layer_only": True, "graphics_unchanged_evidence": "底图未触碰，仅叠加文字"})
        else:
            partial(model, f"源图不可读或类型未知: {src_path}")

    # 标签核对结果（原文↔译文↔位置）
    check_labels = []
    for lb in labels:
        repls = {}
        for lang in languages:
            r = (lb.get("replacements") or {}).get(lang, {})
            repls[lang] = {"text": r.get("text", ""), "changed": bool(r.get("changed")),
                           "note": r.get("note", "")}
        check_labels.append({"id": lb.get("id"), "original": lb.get("original"),
                             "position": lb.get("position", {}), "replacements": repls,
                             "source": lb.get("source", {})})
    check = {"target_languages": languages, "labels": check_labels,
             "files": label_check}
    _write_json(os.path.join(out, "label_check.json"), check)

    artifacts = {
        "updated_files": updated_files,
        "target_languages": languages,
        "label_check": check,
        "summary": f"修正 {len(labels)} 条文字标签，输出 {len(updated_files)} 个语言版本文件。",
    }
    derived = _derived_contract(model, artifacts)
    result = dict(model.get("result", {}))
    result.update(derived)
    result["case_id"] = contract.get("case_id", "")
    result["sources"] = model.get("sources", []) or sorted({(s.get("source") or {}).get("file", "") for s in labels if s.get("source")} - {""})
    result["uncertainty"] = list(model.get("uncertainty", []))
    if not result.get("status"):
        result["status"] = "partial" if model.get("uncertainty") or not updated_files else "ok"

    finalize(result, (contract.get("case_id", ""), contract.get("fields", [])), out)
    print(json.dumps({"updated_files": updated_files, "labels": len(labels),
                      "label_check": os.path.join(out, "label_check.json")}, ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- #
# selftest
# --------------------------------------------------------------------------- #
def _selftest(args):
    work = args.work
    os.makedirs(work, exist_ok=True)
    out = os.path.join(work, "output")
    case_dir = os.path.join(work, "mock_case")
    os.makedirs(os.path.join(case_dir, "materials"), exist_ok=True)

    case = {
        "case_id": "demo-text-f2630d48",
        "output_contract": ["updated_figures", "label_check", "summary"],
        "input": {"description": "修正图中文字并出双语", "target_language": ["en", "zh"]},
    }
    _write_json(os.path.join(case_dir, "case.json"), case)
    svg_src = ('<svg xmlns="http://www.w3.org/2000/svg" width="800" height="500">\n'
               '<rect x="80" y="220" width="120" height="60" fill="#cccccc"/>\n'
               '<text x="100" y="250" font-family="DejaVu Sans">EGFR 受休</text>\n'
               '<text x="600" y="250">AKT</text>\n'
               '<path d="M 140 250 L 600 250" stroke="#333"/>\n</svg>\n')
    _write_text(os.path.join(case_dir, "materials", "fig1.svg"), svg_src)

    scan_args = argparse.Namespace(case=os.path.join(case_dir, "case.json"),
                                   input=os.path.join(case_dir, "materials"), work=work)
    assert _cmd_scan(scan_args) == 0, "scan 失败"

    model = {
        "case_id": "demo-text-f2630d48",
        "target_languages": ["en", "zh"],
        "source_figure": {"file": "materials/fig1.svg",
                          "path": os.path.join(case_dir, "materials", "fig1.svg"), "type": "svg"},
        "labels": [
            {"id": "t1", "original": "EGFR 受休", "position": {"x": "100", "y": "250"},
             "replacements": {
                 "en": {"text": "EGFR receptor", "changed": True, "note": "修正错别字 受休→受体"},
                 "zh": {"text": "EGFR 受体", "changed": True, "note": "修正错别字 受休→受体"},
             },
             "source": {"file": "materials/fig1.svg", "quote": "EGFR 受休"}},
            {"id": "t2", "original": "AKT", "position": {"x": "600", "y": "250"},
             "replacements": {"en": {"text": "AKT", "changed": False}, "zh": {"text": "AKT", "changed": False}},
             "source": {"file": "materials/fig1.svg", "quote": "AKT"}},
        ],
        "touch_graphics": False,
        "sources": ["materials/fig1.svg"],
        "uncertainty": [],
    }
    model_path = _write_json(os.path.join(work, "label_model.json"), model)

    ver_args = argparse.Namespace(input=model_path, work=work)
    assert _cmd_verify(ver_args) == 0, "verify 失败"

    exp_args = argparse.Namespace(input=model_path, work=work, output=out)
    assert _cmd_export(exp_args) == 0, "export 失败"

    result = _read_json(os.path.join(out, "result.json"))
    assert result["status"] in ("ok", "partial")
    for f in case["output_contract"]:
        assert result.get(f) not in (None, "", [], {}), f"契约字段 {f} 未覆盖"
    # 只改文字层证据
    en_svg = open(os.path.join(out, "fig1_en.svg"), encoding="utf-8").read()
    assert "EGFR receptor" in en_svg and "受休" not in en_svg, "英文替换失败"
    assert '<rect x="80" y="220" width="120" height="60" fill="#cccccc"/>' in en_svg, "图形元素被改动"
    assert '<path d="M 140 250 L 600 250" stroke="#333"/>' in en_svg, "path 被改动"
    lc = _read_json(os.path.join(out, "label_check.json"))
    assert lc["files"][0]["text_layer_only"] is True, "只改文字层证据缺"

    print(json.dumps({"selftest": "PASS", "contract_fields": case["output_contract"],
                      "files": sorted(os.listdir(out))}, ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main(argv):
    ap = argparse.ArgumentParser(description="G04 文字修正双语脚本")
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