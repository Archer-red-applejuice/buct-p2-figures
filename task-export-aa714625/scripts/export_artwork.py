#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
export_artwork.py — S06 规范导出与文件检查（buct/p2 figures 赛道）。

两种调用方式（都支持）：

1) 题眼规定的位置参数形式（平台运行时）：
   python3 export_artwork.py <要求.json> <作图脚本.py> <输出目录>
   → 读要求 → 调 make_figure() → 按 file_name 导出 TIFF/PDF/EPS → 逐文件实测写
     preflight.json（required/measured/pass/all_pass）→ 写 result.json。

2) 通用子命令形式（README §3，供本地自检 / evaluator 前置检查）：
   scan   --case <case.json> --input <要求.json 或材料目录> --work <工作目录>
   verify --input <spec.json> --work <工作目录>
   export --input <spec.json> --work <工作目录> --output <输出目录>
   selftest --work <临时目录>

零模型子命令：scan/verify/export/selftest 均不调用模型。
"""
import argparse
import importlib.util
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from contract_utils import finalize, missing_fields, okay, partial  # noqa: E402

FORMAT_ALIAS = {
    "tif": "tiff", "tiff": "tiff",
    "pdf": "pdf",
    "eps": "eps", "ps": "eps",
}
UNIT_TO_INCH = {"inch": 1.0, "in": 1.0, "mm": 1.0 / 25.4, "cm": 1.0 / 2.54,
                "point": 1.0 / 72.0, "pt": 1.0 / 72.0}
COMPRESS_TIFF = {"none": "raw", "raw": "raw", "lzw": "tiff_lzw",
                 "deflate": "tiff_deflate", "zip": "tiff_deflate",
                 "adobe_deflate": "tiff_adobe_deflate", "jpeg": "jpeg"}
DEFAULT_CONTRACT = ["exported_files", "preflight", "summary"]


# --------------------------------------------------------------------------- #
# 基础工具
# --------------------------------------------------------------------------- #
def _resolve(base, env, default):
    return base or os.environ.get(env) or default


def _read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _ext_from_file_name(file_name):
    dot = file_name.rfind(".")
    if dot < 0:
        return ""
    return file_name[dot + 1:].lower()


def _json_safe(o):
    """把 Fraction/numpy 标量等非 JSON 原生类型递归转成可序列化值。"""
    if o is None or isinstance(o, (bool, int, float, str)):
        return o
    if isinstance(o, dict):
        return {str(k): _json_safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_json_safe(x) for x in o]
    try:
        import numbers
        if isinstance(o, numbers.Integral):
            return int(o)
        if isinstance(o, numbers.Real):
            return float(o)
    except Exception:
        pass
    return str(o)


def _norm_color(s):
    s = (s or "").strip().lower().replace("_", "").replace("-", "").replace(" ", "")
    if s in ("gray", "grey", "grayscale", "greyscale", "l", "bw", "blackwhite"):
        return "gray"
    if s in ("cmyk", "cmykcolor"):
        return "cmyk"
    if s in ("rgb", "truecolor", "rgba"):
        return "rgb"
    return s or "rgb"


def _load_case(case_path=None):
    """尽力找到 case.json；找不到返回 (None, [])。"""
    candidates = []
    if case_path:
        candidates.append(case_path)
    candidates += [os.environ.get("CASE_PATH", ""),
                   "/app/work/case.json", "/input/case.json",
                   os.path.join(os.getcwd(), "case.json")]
    for c in candidates:
        if c and os.path.isfile(c):
            try:
                case = _read_json(c)
            except Exception:
                continue
            cid = case.get("case_id") or case.get("id") or ""
            oc = case.get("output_contract") or case.get("outputs") or []
            if isinstance(oc, dict):
                fields = sorted(oc.keys())
            else:
                fields = [x for x in oc if isinstance(x, str)]
            return (str(cid), fields)
    return (None, [])


# --------------------------------------------------------------------------- #
# 要求归一化
# --------------------------------------------------------------------------- #
def normalize_spec(req):
    """把要求.json 归一化成 spec dict。未知键原样保留。"""
    spec = dict(req)
    file_name = str(req.get("file_name") or req.get("filename") or "figure.tiff")
    ext = _ext_from_file_name(file_name)
    fmt = FORMAT_ALIAS.get((req.get("format") or ext or "tiff").lower(), "tiff")
    unit = str(req.get("unit") or "inch").lower()
    factor = UNIT_TO_INCH.get(unit, 1.0)
    width = req.get("width")
    height = req.get("height")
    w_in = float(width) * factor if width is not None else None
    h_in = float(height) * factor if height is not None else None
    dpi = int(req.get("dpi") or req.get("resolution") or 300)
    color = _norm_color(req.get("color_mode") or req.get("colorspace") or req.get("color") or "rgb")
    compression = str(req.get("compression") or req.get("compression_method") or "").lower()
    max_size = req.get("max_file_size") or req.get("file_size_limit")
    spec["_file_name"] = file_name
    spec["_format"] = fmt
    spec["_w_in"] = w_in
    spec["_h_in"] = h_in
    spec["_dpi"] = dpi
    spec["_color"] = color
    spec["_compression"] = compression
    spec["_max_size"] = int(max_size) if max_size is not None else None
    spec["_font_embedded"] = bool(req.get("font_embedded", req.get("embed_fonts", True)))
    spec["_transparency"] = bool(req.get("transparency", False))
    spec["_line_width"] = req.get("line_width")
    return spec


# --------------------------------------------------------------------------- #
# 加载作图脚本的 make_figure()
# --------------------------------------------------------------------------- #
def load_make_figure(path):
    import matplotlib.figure  # noqa: F401  (仅用于类型判断)
    name = "artwork_mod_" + str(abs(hash(os.path.abspath(path))) % (10 ** 9))
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if hasattr(mod, "make_figure") and callable(mod.make_figure):
        try:
            return mod.make_figure()
        except TypeError:
            pass
    if hasattr(mod, "make_figure"):
        fig = mod.make_figure
        if isinstance(fig, matplotlib.figure.Figure):
            return fig
    for attr in dir(mod):
        obj = getattr(mod, attr)
        if isinstance(obj, matplotlib.figure.Figure):
            return obj
    raise RuntimeError("作图脚本中未找到可用的 make_figure() 或 Figure 对象")


# --------------------------------------------------------------------------- #
# 真实导出
# --------------------------------------------------------------------------- #
def save_tiff(fig, out_path, dpi, color, compression):
    import matplotlib
    import numpy as np
    from PIL import Image
    matplotlib.use("Agg", force=True)
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    if not isinstance(getattr(fig, "canvas", None), FigureCanvasAgg):
        FigureCanvasAgg(fig)
    fig.canvas.draw()
    buf = fig.canvas.buffer_rgba()
    w, h = fig.canvas.get_width_height()
    arr = np.asarray(buf, dtype=np.uint8).reshape(h, w, 4)
    im = Image.fromarray(arr.copy(), "RGBA")
    if color == "gray":
        im = im.convert("L")
    elif color == "cmyk":
        im = im.convert("RGB").convert("CMYK")
    else:
        im = im.convert("RGB")
    save_kwargs = {"dpi": (dpi, dpi)}
    if compression:
        c = COMPRESS_TIFF.get(compression, None)
        if c:
            save_kwargs["compression"] = c
    im.save(out_path, format="TIFF", **save_kwargs)
    return out_path


def save_pdf(fig, out_path, dpi, no_compression=False):
    import matplotlib
    matplotlib.use("Agg", force=True)
    rc = matplotlib.rcParams
    old_ft, old_ct = rc.get("pdf.fonttype", 3), rc.get("pdf.compression", 6)
    try:
        rc["pdf.fonttype"] = 42  # 嵌入 TrueType，而非 Type3
        rc["pdf.compression"] = 0 if no_compression else 6
        fig.savefig(out_path, format="pdf", dpi=dpi)
    finally:
        rc["pdf.fonttype"] = old_ft
        rc["pdf.compression"] = old_ct
    return out_path


def save_eps(fig, out_path):
    import matplotlib
    matplotlib.use("Agg", force=True)
    rc = matplotlib.rcParams
    old = rc.get("ps.fonttype", 3)
    try:
        rc["ps.fonttype"] = 42
        fig.savefig(out_path, format="eps")
    finally:
        rc["ps.fonttype"] = old
    return out_path


# --------------------------------------------------------------------------- #
# 真实文件实测（preflight 数据来源）
# --------------------------------------------------------------------------- #
def sniff_format(path):
    with open(path, "rb") as f:
        head = f.read(16)
    if head[:4] in (b"II*\x00", b"MM\x00*"):
        return "tiff"
    if head[:5] == b"%PDF-":
        return "pdf"
    if head[:4] == b"%!PS":
        return "eps"
    return "unknown"


def measure_tiff(path):
    from PIL import Image
    im = Image.open(path)
    w, h = im.size
    dpi = im.info.get("dpi") or (None, None)
    try:
        dpi_x = float(dpi[0]) if dpi and dpi[0] else None
    except Exception:
        dpi_x = None
    mode = im.mode  # RGB / L / CMYK / RGBA
    comp = im.info.get("compression", "raw")
    color = "gray" if mode in ("L", "LA") else ("cmyk" if mode in ("CMYK", "CMYK;I") else "rgb")
    alpha = mode in ("RGBA", "LA", "PA") or "transparency" in im.info
    phys_w = (w / dpi_x) if dpi_x else None
    phys_h = (h / dpi_x) if dpi_x else None
    return {
        "format": "tiff",
        "size_px": [w, h],
        "dpi": dpi_x,
        "physical_size_in": ([round(phys_w, 3), round(phys_h, 3)] if phys_w else None),
        "color_mode": color,
        "compression": str(comp),
        "transparency": bool(alpha),
        "file_size_bytes": os.path.getsize(path),
    }


def measure_pdf(path):
    data = open(path, "rb").read().decode("latin1")
    m = re.search(r"/MediaBox\s*\[([^\]]+)\]", data)
    w_pt = h_pt = None
    if m:
        vals = [float(x) for x in m.group(1).split()]
        if len(vals) == 4:
            w_pt, h_pt = vals[2] - vals[0], vals[3] - vals[1]
    pages = len(re.findall(r"/Type\s*/Page\b", data))
    color = "gray" if "/DeviceGray" in data else ("cmyk" if "/DeviceCMYK" in data else "rgb")
    fonts = len(re.findall(r"/Type\s*/Font\b", data))
    font_files = len(re.findall(r"/FontFile(2|3)?\b", data))
    alpha = ("/ExtGState" in data) or ("/CA " in data) or ("/ca " in data)
    return {
        "format": "pdf",
        "physical_size_in": ([round(w_pt / 72.0, 3), round(h_pt / 72.0, 3)] if w_pt else None),
        "pages": pages,
        "color_mode": color,
        "font_count": fonts,
        "font_embedded_evidence": bool(font_files > 0),
        "transparency": bool(alpha),
        "file_size_bytes": os.path.getsize(path),
    }


def measure_eps(path):
    data = open(path, "rb").read().decode("latin1")
    bb = re.search(r"%%BoundingBox:\s*(-?\d+)\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)", data)
    w_pt = h_pt = None
    if bb:
        w_pt = int(bb.group(3)) - int(bb.group(1))
        h_pt = int(bb.group(4)) - int(bb.group(2))
    color = "gray" if "/DeviceGray" in data else ("cmyk" if "/DeviceCMYK" in data else "rgb")
    fonts = len(re.findall(r"/FontName", data))
    return {
        "format": "eps",
        "physical_size_in": ([round(w_pt / 72.0, 3), round(h_pt / 72.0, 3)] if w_pt else None),
        "color_mode": color,
        "font_count": fonts,
        "file_size_bytes": os.path.getsize(path),
    }


def measure_file(path):
    fmt = sniff_format(path)
    if fmt == "tiff":
        return measure_tiff(path)
    if fmt == "pdf":
        return measure_pdf(path)
    if fmt == "eps":
        return measure_eps(path)
    return {"format": fmt, "file_size_bytes": os.path.getsize(path)}


def _tol_ok(req, meas, tol_rel=0.02):
    """相对容差内视为通过。向量格式无 dpi 时返回 None。"""
    if req is None or meas is None:
        return None
    try:
        r, m = float(req), float(meas)
    except (TypeError, ValueError):
        return None
    if r == 0:
        return m == 0
    return abs(m - r) / abs(r) <= tol_rel


def _dim_match(req, meas, tol_in=0.05):
    if not req or not meas:
        return None
    return all(abs(a - b) <= tol_in for a, b in zip(req, meas))


# --------------------------------------------------------------------------- #
# preflight 生成（required vs measured vs pass）
# --------------------------------------------------------------------------- #
def build_preflight(spec, meas, sources):
    fmt = spec["_format"]
    items = {}

    items["format"] = {
        "required": fmt, "measured": meas.get("format"), "pass": meas.get("format") == fmt,
        "method": "文件魔数嗅探（真实读取文件头）"}

    if meas.get("physical_size_in"):
        req = [spec["_w_in"], spec["_h_in"]] if spec["_w_in"] else None
        items["physical_size_in"] = {
            "required": req, "measured": meas["physical_size_in"],
            "pass": _dim_match(req, meas["physical_size_in"]),
            "method": "TIFF=dpi 换算；PDF/EPS=MediaBox/BoundingBox 点数/72"}

    if fmt == "tiff":
        items["resolution_dpi"] = {
            "required": spec["_dpi"], "measured": meas.get("dpi"),
            "pass": _tol_ok(spec["_dpi"], meas.get("dpi")),
            "method": "PIL 读取 TIFF dpi 标签"}
    else:
        items["resolution_dpi"] = {
            "required": spec["_dpi"], "measured": "vector（与分辨率无关）",
            "pass": True, "method": "PDF/EPS 为矢量格式，无栅格 dpi"}

    items["color_mode"] = {
        "required": spec["_color"], "measured": meas.get("color_mode"),
        "pass": meas.get("color_mode") == spec["_color"],
        "method": "TIFF=PIL 通道模式；PDF/EPS=DeviceRGB/CMYK/Gray 声明"}

    if fmt == "tiff" and spec["_compression"]:
        want = COMPRESS_TIFF.get(spec["_compression"], spec["_compression"])
        items["compression"] = {
            "required": spec["_compression"], "measured": meas.get("compression"),
            "pass": str(meas.get("compression", "")).lower() in (str(want).lower(), str(spec["_compression"]).lower()),
            "method": "PIL 读取 TIFF 压缩方式标签"}

    if fmt in ("pdf", "eps") and spec.get("_font_embedded"):
        items["font_embedded"] = {
            "required": True, "measured": (meas.get("font_embedded_evidence")
                                           if fmt == "pdf" else meas.get("font_count", 0) > 0),
            "pass": (meas.get("font_embedded_evidence", False) if fmt == "pdf"
                     else meas.get("font_count", 0) > 0),
            "method": "PDF=检测 /FontFile 流；EPS=检测 /FontName 声明（启发式，非完整字体合法性校验）"}

    if spec.get("_transparency"):
        items["transparency"] = {
            "required": True, "measured": meas.get("transparency"),
            "pass": bool(meas.get("transparency")),
            "method": "TIFF=alpha/额外通道；PDF=ExtGState/CA 声明；EPS 未测记 None"}

    if spec.get("_line_width") is not None:
        items["line_width"] = {
            "required": spec["_line_width"], "measured": sources.get("line_widths"),
            "pass": sources.get("line_width_matches"),
            "method": "源级检查（读 Figure 艺术家的 linewidth），非栅格逐像素量测"}

    if spec["_max_size"] is not None:
        items["file_size_bytes"] = {
            "required": spec["_max_size"], "measured": meas.get("file_size_bytes"),
            "pass": (meas.get("file_size_bytes") or 0) <= spec["_max_size"],
            "method": "os.path.getsize 实测字节数"}

    passes = [v["pass"] for v in items.values() if v.get("pass") is not None]
    all_pass = bool(passes) and all(passes)
    return {"file_name": spec["_file_name"], "format": fmt, "checks": items, "all_pass": all_pass}


# --------------------------------------------------------------------------- #
# 抽取源级线条宽度（诚实标注为源级）
# --------------------------------------------------------------------------- #
def collect_line_widths(fig):
    import matplotlib.lines  # noqa: F401
    widths = []
    for ax in getattr(fig, "axes", []):
        for line in ax.get_lines():
            widths.append(float(line.get_linewidth()))
    for child in getattr(fig, "get_children", lambda: [])():
        lw = getattr(child, "get_linewidth", None)
        if callable(lw):
            try:
                v = float(lw())
                if v > 0:
                    widths.append(v)
            except Exception:
                pass
    return widths


# --------------------------------------------------------------------------- #
# 主流程（positional 与 export 共用）
# --------------------------------------------------------------------------- #
def run_pipeline(req_path, make_path, out_dir, case_path=None, indent=2):
    import matplotlib
    matplotlib.use("Agg", force=True)
    os.makedirs(out_dir, exist_ok=True)
    req = _read_json(req_path)
    spec = normalize_spec(req)
    fig = load_make_figure(make_path)

    # 版式尺寸
    if spec["_w_in"] and spec["_h_in"]:
        fig.set_size_inches(spec["_w_in"], spec["_h_in"])
    fig.set_dpi(spec["_dpi"])

    out_file = os.path.join(out_dir, spec["_file_name"])
    fmt = spec["_format"]
    if fmt == "tiff":
        save_tiff(fig, out_file, spec["_dpi"], spec["_color"], spec["_compression"])
    elif fmt == "pdf":
        save_pdf(fig, out_file, spec["_dpi"], no_compression=(spec["_compression"] == "none"))
    elif fmt == "eps":
        save_eps(fig, out_file)
    else:
        raise RuntimeError("不支持的目标格式: %r" % fmt)

    line_widths = collect_line_widths(fig)
    lw_match = None
    if spec["_line_width"] is not None and line_widths:
        lw_match = any(abs(w - float(spec["_line_width"])) <= max(0.1, 0.05 * float(spec["_line_width"])) for w in line_widths)
    source_info = {"line_widths": sorted(set(round(w, 3) for w in line_widths)), "line_width_matches": lw_match}

    meas = measure_file(out_file)
    preflight = _json_safe(build_preflight(spec, meas, source_info))
    with open(os.path.join(out_dir, "preflight.json"), "w", encoding="utf-8") as f:
        json.dump(preflight, f, ensure_ascii=False, indent=indent)

    case_id, fields = _load_case(case_path)
    if not fields:
        fields = list(DEFAULT_CONTRACT)
    if not case_id:
        case_id = os.path.splitext(os.path.basename(req_path))[0]

    result = {
        "case_id": case_id,
        "exported_files": [{"file": spec["_file_name"], "format": fmt, "path": out_file}],
        "preflight": os.path.join(out_dir, "preflight.json"),
        "preflight_report": preflight,
        "summary": ("按 %s 导出 %s，preflight all_pass=%s，实测 %d 项检查"
                    % (os.path.basename(req_path), spec["_file_name"],
                       preflight["all_pass"], len(preflight["checks"]))),
        "status": "ok" if preflight["all_pass"] else "partial",
        "sources": [{"file": req_path, "role": "requirements"}, {"file": make_path, "role": "artwork_script"},
                    {"file": out_file, "role": "exported_artwork", "measured": True}],
        "uncertainty": [],
        "change_records": [{"what": "exported + preflight", "basis": "real file measurement"}],
    }
    if not preflight["all_pass"]:
        result = partial(result, "preflight 存在未通过项，详见 preflight_report.checks")
    finalize(result, (case_id, fields), out_dir, indent=indent)
    return {"file": out_file, "preflight": preflight, "result": os.path.join(out_dir, "result.json")}


# --------------------------------------------------------------------------- #
# 子命令
# --------------------------------------------------------------------------- #
def cmd_scan(args):
    req_path = args.input
    if os.path.isdir(req_path):
        cand = [os.path.join(req_path, f) for f in os.listdir(req_path)
                if f.lower().endswith(".json") and f.lower() not in ("case.json",)]
        req_path = cand[0] if cand else req_path
    req = _read_json(req_path)
    spec = normalize_spec(req)
    case_id, fields = _load_case(args.case)
    if not fields:
        fields = list(DEFAULT_CONTRACT)
    out = {
        "case_id": case_id or os.path.splitext(os.path.basename(req_path))[0],
        "req_path": os.path.abspath(req_path),
        "spec": {k: v for k, v in spec.items() if not k.startswith("_")},
        "spec_normalized": {k: v for k, v in spec.items() if k.startswith("_")},
        "output_contract": fields,
        "sources": [{"file": os.path.abspath(req_path), "role": "requirements"}],
    }
    os.makedirs(args.work, exist_ok=True)
    with open(os.path.join(args.work, "spec.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps({"case_id": out["case_id"], "format": spec["_format"],
                      "file_name": spec["_file_name"], "contract_fields": fields},
                     ensure_ascii=False))
    return 0


def cmd_verify(args):
    data = _read_json(args.input)
    failures = []
    specn = data.get("spec_normalized", {})
    if not specn.get("_file_name"):
        failures.append("spec 缺少 file_name")
    fmt = specn.get("_format")
    if fmt not in ("tiff", "pdf", "eps"):
        failures.append("format 不支持: %r" % fmt)
    fields = data.get("output_contract", [])
    missing = missing_fields(data, fields)
    if missing:
        failures.append("契约字段缺失: %s" % missing)
    print(json.dumps({"fail_count": len(failures), "failures": failures,
                      "warn_count": 0, "warnings": []}, ensure_ascii=False))
    return 1 if failures else 0


def cmd_export(args):
    data = _read_json(args.input)
    req_path = data.get("req_path")
    # 找作图脚本：优先 --case 旁 / 材料目录，否则 env
    make_path = args.make_script or os.environ.get("MAKE_SCRIPT", "")
    if not make_path or not os.path.isfile(make_path):
        base = os.path.dirname(req_path)
        for f in os.listdir(base):
            if f.endswith(".py") and f != "export_artwork.py":
                cand = os.path.join(base, f)
                if os.path.isfile(cand):
                    make_path = cand
                    break
    if not os.path.isfile(make_path):
        r = {"case_id": data.get("case_id", ""), "status": "partial",
             "exported_files": [], "preflight": None, "summary": "未找到作图脚本",
             "sources": data.get("sources", []), "uncertainty": ["作图脚本缺失，未导出"]}
        finalize(r, (data.get("case_id", ""), data.get("output_contract", DEFAULT_CONTRACT)), args.output)
        return 1
    try:
        run_pipeline(req_path, make_path, args.output, case_path=args.case)
    except Exception as e:
        r = {"case_id": data.get("case_id", ""), "status": "partial",
             "exported_files": [], "preflight": None,
             "summary": "导出失败: %s" % e,
             "sources": data.get("sources", []), "uncertainty": [str(e)]}
        finalize(r, (data.get("case_id", ""), data.get("output_contract", DEFAULT_CONTRACT)), args.output)
        return 1
    return 0


def cmd_selftest(args):
    import shutil
    import tempfile
    work = args.work or tempfile.mkdtemp(prefix="s06_selftest_")
    demo = os.path.join(HERE, "..", "demo")
    if not os.path.isdir(demo):
        demo = os.path.join(HERE, "..", "..", "demo")
    case_dir = os.path.join(work, "mock_case")
    os.makedirs(os.path.join(case_dir, "materials"), exist_ok=True)
    shutil.copy(os.path.join(demo, "requirements.json"),
                os.path.join(case_dir, "requirements.json"))
    shutil.copy(os.path.join(demo, "make_artwork.py"),
                os.path.join(case_dir, "materials", "make_artwork.py"))
    req_path = os.path.join(case_dir, "requirements.json")
    make_path = os.path.join(case_dir, "materials", "make_artwork.py")
    out_dir = os.path.join(work, "output")

    # scan（对原要求跑一次，验证归一化 + 契约抽取）
    ns = argparse.Namespace(case=None, input=req_path, work=os.path.join(work, "w"))
    cmd_scan(ns)
    spec_path = os.path.join(work, "w", "spec.json")
    data = _read_json(spec_path)
    assert data["spec_normalized"]["_format"] == "tiff", "format 归一化失败"
    assert data["output_contract"], "contract 为空"

    # 对三种格式各真实导出 + preflight（直接走 run_pipeline 覆盖 TIFF/PDF/EPS）
    results = {}
    for fmt in ("tiff", "pdf", "eps"):
        r = _read_json(req_path)
        r["file_name"] = "fig_test.%s" % ("tif" if fmt == "tiff" else fmt)
        r["format"] = fmt
        r2 = os.path.join(case_dir, "requirements_%s.json" % fmt)
        with open(r2, "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False)
        run_pipeline(r2, make_path, out_dir)
        pf = _read_json(os.path.join(out_dir, "preflight.json"))
        results[fmt] = pf
        assert pf["checks"]["format"]["pass"] is True, "格式嗅探失败"
        assert "all_pass" in pf, "preflight 缺 all_pass"
        assert os.path.isfile(os.path.join(out_dir, r["file_name"])), "导出文件缺失"

    res = _read_json(os.path.join(out_dir, "result.json"))
    for fld in DEFAULT_CONTRACT:
        assert fld in res and res[fld] not in ("", [], {}), "result 缺 %s" % fld
    print(json.dumps({"selftest": "PASS", "formats_tested": list(results.keys()),
                      "all_pass_flags": {k: v["all_pass"] for k, v in results.items()},
                      "contract_fields": DEFAULT_CONTRACT,
                      "files": sorted(os.listdir(out_dir))}, ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- #
# 入口
# --------------------------------------------------------------------------- #
def build_parser():
    p = argparse.ArgumentParser(prog="export_artwork.py", description="S06 规范导出与文件检查")
    p.add_argument("--case", default=None)
    p.add_argument("--input", default=None)
    p.add_argument("--work", default=None)
    p.add_argument("--output", default=None)
    p.add_argument("--skill-dir", default=None)
    p.add_argument("--make-script", default=None)
    p.add_argument("cmd", nargs="?", default=None)
    return p


def main(argv):
    argv = list(argv)
    if argv and argv[0] in ("scan", "verify", "export", "selftest", "help", "-h", "--help"):
        parser = build_parser()
        args = parser.parse_args(argv)
        args.work = _resolve(args.work, "WORK_DIR", "/app/work")
        args.output = _resolve(args.output, "OUT_DIR", "/app/output")
        if args.cmd == "help" or args.cmd in ("-h", "--help"):
            parser.print_help()
            return 0
        if args.cmd == "scan":
            return cmd_scan(args)
        if args.cmd == "verify":
            return cmd_verify(args)
        if args.cmd == "export":
            return cmd_export(args)
        if args.cmd == "selftest":
            return cmd_selftest(args)
        parser.print_help()
        return 2

    # 位置参数形式：<要求.json> <作图脚本.py> <输出目录>
    if len(argv) >= 3:
        req_path, make_path, out_dir = argv[0], argv[1], argv[2]
        case_path = os.environ.get("CASE_PATH") or None
        try:
            run_pipeline(req_path, make_path, out_dir, case_path=case_path)
        except Exception as e:
            r = {"case_id": os.path.splitext(os.path.basename(req_path))[0], "status": "partial",
                 "exported_files": [], "preflight": None, "summary": "导出失败: %s" % e,
                 "sources": [{"file": req_path, "role": "requirements"}], "uncertainty": [str(e)]}
            finalize(r, (r["case_id"], list(DEFAULT_CONTRACT)), out_dir)
            print("EXPORT FAILED: %s" % e, file=sys.stderr)
            return 1
        return 0

    print("用法：\n  export_artwork.py <要求.json> <作图脚本.py> <输出目录>\n"
          "  export_artwork.py scan|verify|export|selftest [选项]")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
