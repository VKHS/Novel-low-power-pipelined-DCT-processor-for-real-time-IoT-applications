"""Figures of the model files: the ONNX graph of the 8-point processor (Graphviz), the interface
of the graphs and their rounding functions, the architecture scopes of the largest graph, the
files and how they are made and checked, and the effective transforms recorded in the HDF5 files."""
from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

from . import style as S

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from modelfiles import hdf5 as H  # noqa: E402
from modelfiles import onnx_proto as P  # noqa: E402

KIND_COLOR = {"add": ("#dbeafd", "#257de0"), "round": ("#fde3d1", "#f47230"), "wire": ("#eef0f2", "#8a8f96"),
              "mul": ("#e8e2fb", "#6a4ce2"), "move": ("#d6f3ec", "#00a888")}


def _largest(prefix="pdct", mode="paper") -> str:
    """Name of the largest 1-D processor graph in models/onnx (pdct128_paper here, pdct16_paper in the base repository)."""
    names = [p.stem for p in (ROOT / "models" / "onnx").glob(f"{prefix}*_{mode}.onnx") if "2d" not in p.stem]
    return max(names, key=lambda n: int(n[len(prefix):].split("_")[0]))


def _kind(n) -> str:
    if n.domain == "pdct":
        return "round"
    if n.op_type in ("Add", "Sub", "Neg"):
        return "add"
    if n.op_type == "Mul":
        return "wire" if "/shl" in n.name else "mul"
    return "move"


def _label(n, inits) -> str:
    op = n.op_type
    if n.domain == "pdct":
        return op
    if op == "Add":
        return "+"
    if op == "Sub":
        return "−"
    if op == "Neg":
        return "neg"
    if op == "Mul":
        base = n.name.split("/")[-1].rsplit("_", 1)[0]
        if base.startswith("shl"):
            return f"≪{base[3:]}"
        c = inits.get(n.input[1]) if n.input[1] in inits else inits.get(n.input[0])
        if c is None or np.ndim(c):
            return "×"
        return f"×{int(c)}" if float(c).is_integer() else f"×{float(c):.4g}"
    if op == "Gather":
        return f"x{int(inits[n.input[1]])}"
    return n.name.split("/")[-1].rsplit("_", 1)[0].replace("_", " ")


def onnx_graph(path, ev=None, model="pdct8_paper"):
    """The 8-point ONNX graph, every node, clustered by its place in the architecture."""
    m = P.load(ROOT / "models" / "onnx" / f"{model}.onnx")
    inits = {t.name: P.tensor_value(t) for t in m.graph.initializer}
    prod = {}
    for i, n in enumerate(m.graph.node):
        for o in n.output:
            prod[o] = i
    tree = lambda: defaultdict(tree)  # noqa: E731
    clusters = tree()
    members = defaultdict(list)
    for i, n in enumerate(m.graph.node):
        scope = n.name.split("/")[:-1]
        if not scope:
            scope = ["input"]
        members[tuple(scope)].append(i)
        node = clusters
        for s in scope:
            node = node[s]
    lines = ['digraph G {', 'rankdir=LR; splines=true; nodesep=0.06; ranksep=0.32; newrank=true;',
             'graph [fontname="DejaVu Sans", fontsize=15, labeljust=l, penwidth=1.2, color="#9aa3ad", style=rounded];',
             'node [fontname="DejaVu Sans", fontsize=11, shape=box, style="rounded,filled", height=0.26, width=0.3, margin="0.05,0.02", penwidth=1.1];',
             'edge [color="#7a828c", arrowsize=0.45, penwidth=0.8];',
             'x [label="x  (frames × 8)", shape=box, fillcolor="#fff6d6", color="#c79a00", fontsize=13];',
             'W [label="W", shape=box, fillcolor="#fff6d6", color="#c79a00", fontsize=13];',
             'X [label="X, X_dct", shape=box, fillcolor="#fff6d6", color="#c79a00", fontsize=13];']
    TITLE = {"input": "words of the frame", "align": "input alignment (W)", "dct8": "8-point processor",
             "stage1": "stage 1: butterflies", "stage2": "stage 2: safe scaling, butterflies",
             "stage3": "stage 3: safe scaling, √2/2, butterflies", "stage4": "stage 4: shared rotation unit",
             "rsu": "radius scale-up", "rotation": "Gaussian-integer rotation", "rsd": "scale-down, rounding",
             "ss2": "√2/2", "output": "output words and orthonormal scale"}
    cid = [0]

    def emit(node, path):
        for name, sub in node.items():
            cid[0] += 1
            p = path + (name,)
            lines.append(f'subgraph cluster_{cid[0]} {{ label="{TITLE.get(name, name)}";')
            for i in members.get(p, []):
                n = m.graph.node[i]
                fill, edge = KIND_COLOR[_kind(n)]
                lines.append(f'n{i} [label="{_label(n, inits)}", fillcolor="{fill}", color="{edge}"];')
            emit(sub, p)
            lines.append("}")
    emit(clusters, ())
    for i, n in enumerate(m.graph.node):
        for inp in n.input:
            if inp in prod:
                lines.append(f"n{prod[inp]} -> n{i};")
            elif inp in ("x", "W"):
                lines.append(f"{inp} -> n{i};")
        if n.output[0] in ("X", "X_dct"):
            lines.append(f"n{i} -> X;")
    lines.append("}")
    dot = "\n".join(lines)
    with tempfile.NamedTemporaryFile("w", suffix=".dot", delete=False) as f:
        f.write(dot)
    subprocess.run(["dot", "-Tpng", "-Gdpi=110", f.name, "-o", str(path)], check=True)


# ============================================================================ scope icicle
SCOPE_COLOR = [("dct4", "#f47230"), ("micro", "#ffb48a"), ("fft", "#257de0"), ("stageA", "#8fc1f7"),
               ("dct16", "#6a4ce2"), ("dct8", "#9c9c9c"), ("stage", "#b9b0ee"), ("COR", "#cfc8f5"), ("align", "#c79a00"),
               ("output", "#e0c56e"), ("input", "#e0c56e"), ("dct", "#00b894")]


def _scope_color(name):
    for key, col in SCOPE_COLOR:
        if name.startswith(key) or (key in ("micro",) and key in name):
            return col
    if name[:1] in "AP" or name.startswith("T"):
        return "#fdd0b0"
    return "#d9dde2"


def onnx_scopes(path, ev=None, model=None):
    """Icicle diagram: every node of the largest graph under its architecture scope."""
    model = model or _largest()
    m = P.load(ROOT / "models" / "onnx" / f"{model}.onnx")
    counts = Counter()
    rounding = Counter()
    for n in m.graph.node:
        scope = n.name.split("/")[:-1] or ["input"]
        if scope[0] == "top":
            scope = ["input"]
        for d in range(1, len(scope) + 1):
            counts[tuple(scope[:d])] += 1
            if n.domain == "pdct":
                rounding[tuple(scope[:d])] += 1
    total = len(m.graph.node)
    depth = max(len(k) for k in counts)
    fig, ax = plt.subplots(figsize=(15.5, 6.8))
    ax.set_xlim(0, 1)
    ax.set_ylim(depth + 0.15, -0.05)
    ax.axis("off")

    def children(prefix):
        return sorted([k for k in counts if len(k) == len(prefix) + 1 and k[:len(prefix)] == prefix],
                      key=lambda k: (-counts[k], k))

    width_in = 15.5 * 0.9

    def fits(text, w, fs):
        return max(len(t) for t in text.split("\n")) * 0.66 * fs / 72 < w * width_in - 0.08

    def draw(prefix, x0, width, level):
        for k in children(prefix):
            w = width * counts[k] / max(sum(counts[c] for c in children(prefix)), 1)
            name = k[-1]
            ax.add_patch(Rectangle((x0, level + 0.04), w, 0.92, facecolor=_scope_color(name), edgecolor="white", lw=1.2))
            options = [(f"{name}\n{counts[k]:,} nodes, {rounding[k]:,} roundings" if rounding[k] else
                        f"{name}\n{counts[k]:,} nodes", 8.6), (f"{name}\n{counts[k]:,} nodes", 8.2),
                       (f"{name}\n{counts[k]:,}", 7.6), (name, 7.2), (name, 6.0)]
            for txt, fs in options:
                if fits(txt, w, fs):
                    ax.text(x0 + w / 2, level + 0.5, txt, ha="center", va="center", fontsize=fs, color=S.INK)
                    break
            else:
                if w * width_in > 0.12:
                    ax.text(x0 + w / 2, level + 0.5, name, ha="center", va="center", fontsize=6.0, color=S.INK,
                            rotation=90)
            draw(k, x0, w, level + 1)
            x0 += w
    draw((), 0.0, 1.0, 0)
    nesting = ("fold and recursion, DCT-IV units, table units, micro-rotation pipelines"
               if any(k[-1].startswith("dct4_") for k in counts) else
               "processor, its 8-point parts, stages, rotation units and their scale-up, rotation and scale-down")
    ax.text(0.0, -0.02, f"{model}.onnx: {total:,} nodes; width of a box = nodes in its scope; levels = the "
            f"architecture's nesting ({nesting})", transform=ax.transData, fontsize=9, color=S.INK2, va="bottom")
    S.save(fig, path)


# ============================================================================ files and checks
H5_GROUPS = {"transform": "dct, effective, error  (M × M)",
             "timing": "latency{more}",
             "operations": "every operation of the graph by scope",
             "resources": "inventory of the RTL (counted)",
             "accuracy": "SQNR, photographs, compression, ladder",
             "vectors": "x, X, stim, expect",
             "onnx": "model_1d, model_2d: the graphs, embedded"}


def model_files(path, ev=None):
    man = json.loads((ROOT / "models" / "manifest.json").read_text())
    onnx = [f for f in man["files"] if f["file"].startswith("onnx/")]
    h5 = [f for f in man["files"] if f["file"].startswith("h5/")]
    rep = man["vector_replay"]
    runs = rep["onnxruntime"] or rep["numpy_interpreter"]
    n_ok, n_sets, words = sum(r["ok"] for r in runs), len(runs), sum(r["words"] for r in runs)
    big = H.read_tree(ROOT / "models" / "h5" / f"{_largest()}.h5")
    extended = any(k.startswith("dct4_") for k in big["architecture"])
    modules = "core8, core16, scalable,\ndct4, trot, dct2d (one source of truth)" if extended else \
        "core8, core16, rotator, fixedpoint,\ndct2d (one source of truth)"
    fig, ax = S.canvas(17.6, 9.4, scale=0.84)
    # sources
    S.box(ax, 0.3, 6.9, 4.6, 1.6, "", fill=S.BF_FILL, edge=S.BF_EDGE, lw=1.2, radius=0.08)
    S.label(ax, 2.6, 8.05, "Python bit-accurate models", fs=9.2, color=S.INK, bold=True)
    S.label(ax, 2.6, 7.45, "python/pdct: " + modules, fs=7.3, color=S.INK2)
    S.box(ax, 0.3, 4.6, 4.6, 1.6, "", fill=S.MEM_FILL, edge=S.MEM_EDGE, lw=1.2, radius=0.08)
    S.label(ax, 2.6, 5.75, "build record and vectors", fs=9.2, color=S.INK, bold=True)
    S.label(ax, 2.6, 5.15, "artifact/data/evidence.json,\nvectors/ (golden sets)", fs=7.3, color=S.INK2)
    # tracer
    S.box(ax, 6.0, 6.9, 4.4, 1.6, "", fill=S.HL_FILL, edge=S.HL_EDGE, lw=1.2, radius=0.08)
    S.label(ax, 8.2, 8.05, "tracer (modelfiles/trace.py)", fs=9.2, color=S.INK, bold=True)
    S.label(ax, 8.2, 7.45, "runs the models on symbolic columns:\nevery +, −, shift, rounding -> an ONNX node", fs=7.3,
            color=S.INK2)
    S.arrow(ax, (4.9, 7.7), (6.0, 7.7))
    # onnx
    n1 = sum(1 for f in onnx if f["file"].startswith("onnx/pdct") and "2d" not in f["file"])
    n2 = sum(1 for f in onnx if f["file"].startswith("onnx/pdct2d"))
    nr = sum(1 for f in onnx if "reference" in f["file"])
    kinds = sorted({k.rstrip("0123456789") for f in (ROOT / "models" / "onnx").glob("pdct*.onnx")
                    for k in (fn.name for fn in P.load(f).functions)})
    fnames = ", ".join(f"{k}1" if k == "rno" else f"{k}<s>" for k in kinds) + (", rno<s>" if "rno" in kinds else "")
    S.box(ax, 11.4, 6.6, 6.05, 2.2, "", fill="#ffffff", edge=S.INK2, lw=1.1, radius=0.08)
    S.label(ax, 11.6, 8.4, f"models/onnx: {len(onnx)} ONNX graphs (opset {man['onnx']['opset']}, IR {man['onnx']['ir_version']})",
            fs=8.8, color=S.INK, bold=True, ha="left")
    S.label(ax, 11.6, 7.55, f"{n1} processors  pdct<M>_<set>: x, W -> X, X_dct\n{n2} 2-D processors  pdct2d<M>_<set>\n"
            f"{nr} references  dct<M>_reference (double precision)", fs=7.4, color=S.INK2, ha="left")
    S.label(ax, 11.6, 6.85, f"rounding = local functions {fnames} of domain 'pdct'", fs=7.0, color=S.HL_EDGE, ha="left")
    S.arrow(ax, (10.4, 7.7), (11.4, 7.7))
    # h5
    groups = [g for g in ("transform", "architecture", "timing", "operations", "resources", "fpga", "accuracy",
                          "vectors", "onnx") if g in big]
    desc = dict(H5_GROUPS)
    desc["architecture"] = ("pipeline, rotation and table units, FFT, maps" if extended else
                            "pipeline stages, registers, adders, rotation units")
    desc["timing"] = "latency, leaves, clock schedule" if extended else "latency (8-point, 8 × 8)"
    fp = big.get("fpga", {}).get("attrs", {}).get("status", "")
    desc["fpga"] = "quoted (8, 16), projected with ranges (32+)" if "PROJECTED" in str(fp) else \
        "the paper's measured design, quoted"
    desc["vectors"] = "x, X, stim, expect" if extended else "x, X (stim, expect: streamed sets)"
    hgt = 1.3 + 0.43 * len(groups)
    top = 5.9
    S.box(ax, 11.4, top - hgt, 6.05, hgt, "", fill="#ffffff", edge=S.INK2, lw=1.1, radius=0.08)
    S.label(ax, 11.6, top - 0.4, f"models/h5: {len(h5)} HDF5 files pdct<M>_<set>.h5", fs=8.8, color=S.INK, bold=True,
            ha="left")
    for i, g in enumerate(groups):
        y = top - 1.05 - i * 0.43
        S.label(ax, 11.75, y, g + ("/<set>/" if g == "vectors" else "/"), fs=7.6, color=S.MEM_EDGE, ha="left", bold=True)
        S.label(ax, 13.6, y, desc[g], fs=7.1, color=S.INK2, ha="left")
    S.path(ax, [(4.9, 5.4), (10.9, 5.4), (10.9, top - 2.45), (11.4, top - 2.45)], color=S.MEM_EDGE, lw=1.2, arrow_end=True)
    S.label(ax, 8.0, 5.65, "constants, tables, timing, results, vectors" if extended else
            "constants, timing, results, vectors", fs=7.0, color=S.MEM_EDGE)
    S.path(ax, [(14.4, 6.6), (14.4, 5.9)], color=S.INK2, lw=1.0, arrow_end=True)
    S.label(ax, 14.55, 6.25, "graphs, effective transform, operations", fs=6.8, color=S.INK2, ha="left")
    S.path(ax, [(2.6, 4.6), (2.6, 3.8)], color=S.MEM_EDGE, lw=1.0, ls=(0, (4, 3)), arrow_end=True)
    S.path(ax, [(11.4, 6.9), (10.0, 6.9), (10.0, 3.8)], color=S.INK2, lw=1.0, ls=(0, (4, 3)), arrow_end=True)
    # checks
    S.box(ax, 0.3, 0.9, 10.0, 2.9, "", fill=S.IO_FILL, edge=S.INK2, lw=1.0, radius=0.08)
    S.label(ax, 0.5, 3.4, "checks (scripts/make_models.py --check, python/tests/test_models.py)", fs=8.8, color=S.INK,
            bold=True, ha="left")
    ver = rep.get("onnxruntime_version")
    lines = [f"every golden vector set through the ONNX graphs: {n_ok} / {n_sets} sets, {words:,} words bit for bit"
             + (f" (ONNX Runtime {ver})" if ver else ""),
             "the same through the repository's NumPy interpreter of the graphs (a second route)",
             "every W from 8 to 24 against the Python model on random frames and blocks",
             "ONNX bytes, HDF5 content digests and models/README.md equal a rebuild from the sources",
             "effective transform from the graph: SQNR limit equal to the 1-D SQNR at W = 24"]
    for i, t in enumerate(lines):
        S.label(ax, 0.6, 2.85 - i * 0.42, "•  " + t, fs=7.6, color=S.INK2, ha="left")
    S.save(fig, path)


# ============================================================================ interface and rounding functions
OP_LABEL = {"BitwiseAnd": "&", "BitwiseOr": "|", "Sub": "−", "Add": "+", "Div": "÷", "Greater": ">", "Equal": "=",
            "And": "and", "Or": "or", "Where": "where", "Cast": "to int64", "Identity": "y"}
FUNC_TITLE = {"rno1": "rno1: von Neumann rounding (jamming)", "rno": "rno<s>: round half to odd",
              "rne": "rne<s>: round half to even (convergent)", "rnd": "rnd<s>: round half up"}
FUNC_HW = {"rno1": "(z >>> 1) | z[0]: the dropped bit OR-ed into the LSB, no adder; unbiased, and a word "
                   "cannot overflow",
           "rno": "q = z >>> s, r = z[s−1:0]; q + 1 if r > 2^(s−1), q | 1 if r = 2^(s−1), else q",
           "rne": "(z >>> s) + (z[s−1] & (z[s] | z[s−2:0] ≠ 0)); unbiased",
           "rnd": "(z >>> s) + z[s−1], the dropped MSB as the carry-in"}
PLACES = [(r"micro", "micro-rotations of the table units"), (r"rsd", "scale-down of the rotation units"),
          (r"ss2", "√2/2 scalings"), (r"W8_\w+", "W8 twiddle units"), (r"[APT]\d+(\.\d+)?", "scale-down of the table units"),
          (r"stageA", "stage A of the DCT-IV units"), (r"fft", "FFT butterflies"), (r"align", "input alignment at W = 8"),
          (r"stage[23]", "safe scaling of the butterflies"), (r"dct\d+", "halving in the folds")]


def _usage() -> dict:
    """Where each kind of rounding function is called: the innermost scope of every call in every graph."""
    import re
    out = defaultdict(list)
    for f in sorted((ROOT / "models" / "onnx").glob("pdct*.onnx")):
        for n in P.load(f).graph.node:
            if n.domain != "pdct":
                continue
            kind = "rno1" if n.op_type == "rno1" else n.op_type.rstrip("0123456789")
            place = next((txt for part in reversed(n.name.split("/")[:-1]) for key, txt in PLACES
                          if re.fullmatch(key, part)), None)
            if place and place not in out[kind]:
                out[kind].append(place)
    return out


def _const_text(v) -> str:
    v = int(v)
    if v > 2 and (v & (v - 1)) == 0:
        return f"2^{v.bit_length() - 1}"
    if v > 2 and ((v + 1) & v) == 0:
        return f"2^{(v + 1).bit_length() - 1} − 1"
    return str(v)


def _function_png(f, out: Path):
    lines = ['digraph F {', 'rankdir=TB; nodesep=0.12; ranksep=0.18;',
             'node [fontname="DejaVu Sans", fontsize=12, shape=box, style="rounded,filled", height=0.3, width=0.4, '
             'margin="0.06,0.03", penwidth=1.1];', 'edge [color="#7a828c", arrowsize=0.5, penwidth=0.9];',
             'z [label="z", fillcolor="#fff6d6", color="#c79a00"];']
    prod = {"z": "z"}
    for i, n in enumerate(f.node):
        if n.op_type == "Constant":
            val = P.tensor_value(n.attribute[0].t)
            lines.append(f'n{i} [label="{_const_text(val)}", fillcolor="#eef0f2", color="#8a8f96", fontsize=11];')
        elif n.op_type == "Identity":
            lines.append(f'n{i} [label="y", fillcolor="#fff6d6", color="#c79a00"];')
        else:
            fill, edge = (("#fde3d1", "#f47230") if n.op_type in ("Greater", "Equal", "And", "Or", "Where", "Cast")
                          else ("#dbeafd", "#257de0"))
            lines.append(f'n{i} [label="{OP_LABEL.get(n.op_type, n.op_type)}", fillcolor="{fill}", color="{edge}"];')
        for o in n.output:
            prod[o] = f"n{i}"
        for inp in n.input:
            if inp in prod:
                lines.append(f"{prod[inp]} -> n{i};")
    lines.append("}")
    with tempfile.NamedTemporaryFile("w", suffix=".dot", delete=False) as fh:
        fh.write("\n".join(lines))
    subprocess.run(["dot", "-Tpng", "-Gdpi=160", fh.name, "-o", str(out)], check=True)


def onnx_functions(path, ev=None):
    """(a) the interface of a processor graph and how W enters it; (b-) the rounding primitives
    as they are in the files: the local functions of domain 'pdct', node by node."""
    funcs = {}
    for f in sorted((ROOT / "models" / "onnx").glob("pdct*.onnx")):
        for fn in P.load(f).functions:
            funcs.setdefault(fn.name, fn)
    pick = {}
    for name in sorted(funcs, key=lambda n: (n.rstrip("0123456789"), int(n[len(n.rstrip("0123456789")):]))):
        kind = name.rstrip("0123456789")
        key = "rno1" if name == "rno1" else kind
        if key not in pick and not (kind == "rnd" and name == "rnd1"):
            pick[key] = funcs[name]
    order = [k for k in ("rno1", "rno", "rne", "rnd") if k in pick]
    import matplotlib.image as mpimg
    fig = plt.figure(figsize=(15.6, 10.2))
    gs = fig.add_gridspec(2, len(order), height_ratios=[0.6, 1.0], hspace=0.1, wspace=0.1, left=0.03, right=0.98,
                          top=0.97, bottom=0.03)
    # (a) interface
    ax = fig.add_subplot(gs[0, :])
    ax.set_xlim(0, 15.6)
    ax.set_ylim(0, 3.5)
    ax.axis("off")
    S.panel_label(ax, "a", x=-0.005, y=1.0)
    io = dict(fill="#fff6d6", edge="#c79a00", lw=1.1, radius=0.06)
    S.box(ax, 0.05, 2.05, 2.1, 0.95, "", **io)
    S.label(ax, 1.1, 2.68, "x", fs=9.5, color=S.INK, bold=True)
    S.label(ax, 1.1, 2.3, "int32 [frames, M]\n(2-D: [frames, M, M])", fs=7.0, color=S.INK2)
    S.box(ax, 0.05, 0.45, 2.1, 0.95, "", **io)
    S.label(ax, 1.1, 1.08, "W", fs=9.5, color=S.INK, bold=True)
    S.label(ax, 1.1, 0.72, "int64 scalar, 8 … 24\n(a graph input of its own)", fs=7.0, color=S.INK2)
    S.box(ax, 2.75, 2.05, 3.0, 0.95, "", fill=S.MEM_FILL, edge=S.MEM_EDGE, lw=1.1, radius=0.06)
    S.label(ax, 4.25, 2.7, "input alignment (scope align)", fs=8.2, color=S.INK, bold=True)
    S.label(ax, 4.25, 2.3, "F = W − 9;  W ≥ 9: x · 2^F\nW = 8: rno1(x)  (Where on W < 9)", fs=7.0, color=S.INK2)
    S.arrow(ax, (2.15, 2.52), (2.75, 2.52))
    S.path(ax, [(2.15, 0.92), (2.45, 0.92), (2.45, 2.2), (2.75, 2.2)], color=S.INK2, lw=1.0, arrow_end=True)
    S.box(ax, 6.35, 1.7, 4.9, 1.65, "", fill=S.HL_FILL, edge=S.HL_EDGE, lw=1.2, radius=0.06)
    S.label(ax, 8.8, 3.0, "the processor, operation for operation (int64)", fs=8.4, color=S.INK, bold=True)
    S.label(ax, 8.8, 2.3, "Add, Sub, Neg: adders and subtracters\nMul by 2^k: wiring shifts (shl<k>)\n"
            "Mul by constants: Gaussian-integer products\nrounding: calls of the local functions below",
            fs=7.0, color=S.INK2)
    S.arrow(ax, (5.75, 2.52), (6.35, 2.52))
    S.label(ax, 8.8, 1.45, "W enters only here and at the output: the arithmetic inside is the same for every W",
            fs=7.0, color=S.HL_EDGE)
    S.box(ax, 11.85, 2.3, 3.7, 0.95, "", **io)
    S.label(ax, 13.7, 2.95, "X  (Cast int32)", fs=8.4, color=S.INK, bold=True)
    S.label(ax, 13.7, 2.58, "the processor's words; F = W − 9\nfraction bits (2-D: W − 10)", fs=7.0, color=S.INK2)
    S.box(ax, 11.85, 0.85, 3.7, 1.15, "", **io)
    S.label(ax, 13.7, 1.68, "X_dct  (double)", fs=8.4, color=S.INK, bold=True)
    S.label(ax, 13.7, 1.22, "X · 2^−F · √(M/4)  (2-D: · M/4)\n= the orthonormal DCT-II", fs=7.0, color=S.INK2)
    S.arrow(ax, (11.25, 2.75), (11.85, 2.75))
    S.path(ax, [(11.25, 2.0), (11.55, 2.0), (11.55, 1.42), (11.85, 1.42)], color=S.INK2, lw=1.0, arrow_end=True)
    S.path(ax, [(2.15, 0.72), (11.7, 0.72), (11.7, 1.0), (11.85, 1.0)], color=S.INK2, lw=1.0, arrow_end=True)
    # (b-) the functions, all drawn at one scale; titles and notes placed on the grid cells
    import textwrap
    use = _usage()
    with tempfile.TemporaryDirectory() as td:
        imgs = []
        for key in order:
            out = Path(td) / f"{pick[key].name}.png"
            _function_png(pick[key], out)
            imgs.append(mpimg.imread(out))
    Wmax = max(im.shape[1] for im in imgs)
    Hmax = max(im.shape[0] for im in imgs)
    for i, (key, img) in enumerate(zip(order, imgs)):
        fn = pick[key]
        cell = gs[1, i].get_position(fig)
        ax = fig.add_axes([cell.x0, cell.y0 + 0.13 * cell.height, cell.width, 0.78 * cell.height])
        x0 = (Wmax - img.shape[1]) / 2
        ax.imshow(img, interpolation="lanczos", extent=(x0, x0 + img.shape[1], img.shape[0], 0))
        ax.set_xlim(-0.04 * Wmax, 1.04 * Wmax)
        ax.set_ylim(Hmax * 1.02, -0.02 * Hmax)
        ax.set_anchor("N")
        ax.axis("off")
        name = fn.name if key == "rno1" else f"{fn.name}; every s alike"
        fig.text(cell.x0, cell.y1 - 0.005, "bcde"[i], fontsize=11, fontweight="bold", color=S.INK, va="top")
        fig.text(cell.x0 + 0.018, cell.y1 - 0.005, f"{FUNC_TITLE[key]}\n({name}: {len(fn.node)} nodes)", fontsize=8.6,
                 fontweight="bold", color=S.INK, va="top")
        chars = int(cell.width * fig.get_figwidth() * 72 / (7.2 * 0.56))
        body = textwrap.fill(FUNC_HW[key], chars) + "\n" + textwrap.fill("used in: " + ", ".join(use[key]), chars)
        fig.text(cell.x0, cell.y0 + 0.11 * cell.height, body, fontsize=7.2, color=S.INK2, va="top", ha="left")
    S.save(fig, path)


def effective(path, ev=None):
    files = sorted((ROOT / "models" / "h5").glob("pdct*_*.h5"))
    lim = defaultdict(dict)
    mats = {}
    for f in files:
        t = H.read_tree(f)
        M, mode = int(t["attrs"]["transform_size"]), str(t["attrs"]["constant_set"])
        lim[mode][M] = float(t["transform"]["attrs"]["sqnr_limit_db"])
        mats[(M, mode)] = t["transform"]["error"]
    Mbig = max(M for M, _ in mats)
    fig = plt.figure(figsize=(15.6, 4.7))
    gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 1.05], wspace=0.5)
    for i, mode in enumerate(("paper", "fine")):
        ax = fig.add_subplot(gs[0, i])
        S.panel_label(ax, "ab"[i])
        E = np.abs(mats[(Mbig, mode)])
        im = ax.imshow(np.log10(np.maximum(E, 1e-12)), cmap="magma_r", vmin=-8 if mode == "fine" else -5,
                       vmax=-4 if mode == "fine" else -1.5, interpolation="nearest")
        ax.set_title(f"{S.MODE_LABEL[mode]}, {Mbig} points", loc="left", fontsize=9.2)
        ax.set_xlabel("input sample n")
        ax.set_ylabel("coefficient k")
        ax.grid(False)
        cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        cb.set_label("log10 |effective − DCT|", fontsize=8)
    ax = fig.add_subplot(gs[0, 2])
    S.panel_label(ax, "c")
    for mode in ("paper", "fine"):
        Ms = sorted(lim[mode])
        ax.plot(Ms, [lim[mode][M] for M in Ms], color=S.MODE_COLOR[mode], label=S.MODE_LABEL[mode],
                **S.marker_kw(S.MODE_COLOR[mode], 6))
    ax.set_xscale("log", base=2)
    ax.set_xticks(sorted(lim["paper"]))
    ax.set_xticklabels([str(M) for M in sorted(lim["paper"])])
    ax.minorticks_off()
    ax.set_xlabel("transform size M")
    ax.set_ylabel("SQNR limit of the constants (dB)")
    ax.set_title("limit set by the constants, " + ("every size" if len(lim["paper"]) > 2 else "both sizes"),
                 loc="left", fontsize=9.2)
    ax.legend(loc="center right")
    S.save(fig, path)
