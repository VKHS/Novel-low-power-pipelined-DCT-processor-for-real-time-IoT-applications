#!/usr/bin/env python3
"""Write the model files of every processor: ONNX graphs and HDF5 files (models/).

    python3 scripts/make_models.py            write models/onnx, models/h5 and models/manifest.json
    python3 scripts/make_models.py --check    rebuild in memory and compare with models/ (ONNX bytes,
                                              HDF5 content digests), then replay every golden vector
                                              set through the ONNX graphs

ONNX (models/onnx/)
    pdct<M>_<set>.onnx     the M-point processor, bit-accurate: x (int32 [frames, M]) and W
                           (int64 scalar, 8 ... 24) -> X (int32, the processor's words) and X_dct
                           (double, the same scaled to the orthonormal DCT)
    pdct2d<M>_<set>.onnx   the 2-D processor on M x M blocks (rows, transpose, columns)
    dct<M>_reference.onnx, dct2d<M>_reference.onnx   the double-precision orthonormal DCT-II
    The graphs are traced from the Python models (scripts/modelfiles/trace.py); the rounding
    primitives are ONNX local functions; every node is named after its place in the architecture.

HDF5 (models/h5/pdct<M>_<set>.h5), one per processor and constant set: the transform matrices
(exact DCT and the processor's effective transform), the architecture (pipeline stages, registers,
adders, rotation units; from M = 32 on the DCT-IV units with their table units, FFT stages and
stage-1 address maps), timing, the operation inventory of the graph, resources and FPGA figures
where the build record has them (quoted from the paper, or projected and marked as such), accuracy
and experiment results, every golden vector set of the processor, and both ONNX graphs embedded.

models/README.md is the index of the files (written by this script; --check compares it too).
Everything in a file is computed by this repository's code or copied from its build record
(artifact/data/evidence.json); see docs/models.md.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import importlib
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "scripts"))

from modelfiles import evaluate as E  # noqa: E402
from modelfiles import hdf5 as H  # noqa: E402
from modelfiles import onnx_proto as P  # noqa: E402
from modelfiles import trace  # noqa: E402

EV = json.loads((ROOT / "artifact" / "data" / "evidence.json").read_text(encoding="utf-8"))
OUT = ROOT / "models"
MODES = ("paper", "fine")
MODE_NAME = {"paper": "the paper's constants", "fine": "the fine constants"}
EXTENDED = importlib.util.find_spec("pdct.scalable") is not None
SIZES = (8, 16, 32, 64, 128) if EXTENDED else (8, 16)
KIND_M = {"dct8": 8, "dct2d8": 8, "dct16": 16, "dct32": 32, "dct64": 64, "dct128": 128}
CIT = EV["meta"]["citation"]
REPO = EV["meta"]["repository"]
BASE = EV["meta"].get("base_repository")            # the extended repository names the base one
SOURCE = EV["meta"]["source"]["sha256"]


# ============================================================================ ONNX
def latency(M: int, mode: str):
    if M == 8:
        return EV["implementation"]["latency"]
    for r in EV.get("timing", []):
        if r["n"] == M and r["mode"] == mode:
            return r["latency"]
    return None


def processor_doc(M: int, mode: str, two_d: bool) -> str:
    what = (f"2-D {M} x {M} DCT processor (row pass, transpose buffer, column pass)" if two_d
            else f"{M}-point DCT processor")
    if M == 8:
        arch = ("The paper's 8-point pipeline: stage 1 butterflies, stage 2 safe scaling (von Neumann rounding) and "
                "butterflies, stage 3 safe scaling, sqrt(2)/2 scaling and butterflies, stage 4 the shared rotation unit "
                "(COR.1-COR.3: radius scale-up, Gaussian-integer rotation, radius scale-down, rounding half to even).")
    elif M == 16:
        arch = ("The paper's 16-point processor: stage 1 folds the input; the even half is the 8-point graph on the "
                "halved sums; the odd half is the 8-point DCT-IV unit (stage A, rotation units O1-O4, stage 5).")
    else:
        arch = (f"Recursive halving: stage 1 folds the input (s = x(n) + x({M}-1-n), halved, to the {M // 2}-point "
                f"processor; d = x(n) - x({M}-1-n) to a DCT-IV unit of {M // 2} points: stage A, table rotation unit A, "
                "two FFTs on radix-2 delay-feedback butterflies with their twiddles, table rotation unit P); the "
                "recursion ends in the paper's 16-point processor.")
    gain = f"(M/4) 2^-F, F = W - 10" if two_d else "sqrt(M/4) 2^-F, F = W - 9"
    return (f"Bit-accurate model of the {what} with {MODE_NAME[mode]}, from the paper "
            f"\"{CIT['title']}\" ({CIT['journal']} {CIT['volume']}, {CIT['article']}, {CIT['year']}, doi:{CIT['doi']}) "
            f"and its repository {REPO}. {arch} "
            f"Inputs: x, signed 8-bit samples carried as int32 ({'blocks [frames, M, M], rows in raster order' if two_d else '[frames, M] in natural order'}); "
            f"W, the word length (int64 scalar, 8 ... 24). Outputs: X, the processor's output words "
            f"(int32, two's complement, the same integers as the RTL, HLS and MATLAB models and the golden vectors); "
            f"X_dct, the same scaled by {gain} to the orthonormal DCT-II. "
            "Integers are int64 inside; an arithmetic right shift by s is (z - (z & (2^s - 1))) / 2^s; the rounding "
            "primitives are local functions of the domain 'pdct' (rno1: von Neumann rounding; rno<s>: round half to "
            "odd; rne<s>: round half to even; rnd<s>: round half up). Node names give the place of "
            "every operation in the architecture. Traced from the repository's Python model, so the graph is that "
            "model operation for operation; checked against the golden vectors in ONNX Runtime.")


def onnx_models() -> dict:
    """name -> (ModelProto, Builder | None, info)."""
    out = {}
    for M in SIZES:
        for mode in MODES:
            for two_d in (False, True):
                name = f"pdct{'2d' if two_d else ''}{M}_{mode}"
                g, b = trace.build(name, M, mode, two_d=two_d)
                lat = latency(M, mode) if not two_d else (EV["implementation"]["latency_2d"] if M == 8 else None)
                no_cycles = "per-frame model (no cycle model of this processor in the repository)"
                meta = {"title": f"{'2-D ' if two_d else ''}{M}{' x ' + str(M) if two_d else '-point'} DCT processor, "
                                 f"{MODE_NAME[mode]} (bit-accurate)",
                        "paper": f"{CIT['authors']}. {CIT['title']}. {CIT['journal']} {CIT['volume']}, {CIT['article']} ({CIT['year']})",
                        "doi": CIT["doi"], "repository": REPO, "transform_size": M, "dimensions": 2 if two_d else 1,
                        "constant_set": mode, "inputs": "x: int32 samples -128..127; W: int64 scalar word length 8..24",
                        "outputs": "X: int32 processor words; X_dct: double, orthonormal DCT-II scale",
                        "fraction_bits": "W - 10" if two_d else "W - 9",
                        "output_gain": f"1/{M // 4} (orthonormal 2-D DCT = {M // 4} x output)" if two_d
                                       else f"1/sqrt({M}/4) (orthonormal DCT = sqrt({M}/4) x output)",
                        "latency_clocks": lat if lat is not None else no_cycles,
                        "source_sha256": SOURCE, "license": "MIT"}
                out[name] = (trace.model(g, b, processor_doc(M, mode, two_d), meta), b)
        for two_d in (False, True):
            name = f"dct{'2d' if two_d else ''}{M}_reference"
            doc = (f"Double-precision orthonormal DCT-II of {'M x M blocks' if two_d else 'M-point frames'}, M = {M}: "
                   "the reference of every accuracy figure of the repository "
                   f"{REPO}. X = C x (C x C^T in 2-D).")
            out[name] = (trace.reference(M, two_d, doc, {"title": f"{'2-D ' if two_d else ''}DCT-II reference, M = {M}",
                                                          "repository": REPO, "license": "MIT"}), None)
    return out


# ============================================================================ vectors
def _ints(path: Path):
    return [[int(v) for v in line.split()] for line in path.read_text().splitlines() if line.strip()]


def _hex(path: Path):
    return [int(v, 16) for v in path.read_text().split()]


def _sext(v, w):
    v = np.asarray(v, dtype=np.int64)
    return np.where(v >= 1 << (w - 1), v - (1 << w), v)


def vector_sets(M: int, mode: str) -> dict:
    out = {}
    for name, e in EV["vectors"]["sets"].items():
        if KIND_M.get(e["kind"]) != M or e["mode"] != mode:
            continue
        files = {k.split(".")[0]: ROOT / "vectors" / f"{name}_{k}" for k in e["files"]}
        g = {"attrs": {k: v for k, v in e.items() if k != "files" and not isinstance(v, (dict, list))}}
        g["attrs"].update({f"sha256_{k}": v["sha256"] for k, v in e["files"].items()})
        g["attrs"]["description"] = (
            "x: input frames (signed 8-bit samples); X: the processor's outputs of every frame"
            + ("; blocks of 8 x 8 in raster order, X in column order (v outer, u inner) as in the files" if e["kind"] == "dct2d8" else "")
            + ("; stim: the streamed input words (bit 8 = in_valid, bits 7:0 = sample); expect: the output words in order"
               if "stim.hex" in e["files"] else ""))
        x = np.array(_ints(files["in"]), dtype=np.int16)
        X = np.array(_ints(files["out"]), dtype=np.int32)
        if e["kind"] == "dct2d8":
            x = x.reshape(-1, 8, 8)
        g["x"], g["X"] = x, X
        if "stim" in files:
            g["stim"] = np.array(_hex(files["stim"]), dtype=np.uint16)
            g["expect"] = _sext(_hex(files["expect"]), e["w"]).astype(np.int32)
        out[name] = g
    return out


def replay(models: dict, runner) -> list[dict]:
    """Every vector set through the ONNX graphs: (set, model, frames, words, ok)."""
    res = []
    for name, e in EV["vectors"]["sets"].items():
        M = KIND_M[e["kind"]]
        two_d = e["kind"] == "dct2d8"
        mname = f"pdct{'2d' if two_d else ''}{M}_{e['mode']}"
        x = np.array(_ints(ROOT / "vectors" / f"{name}_in.txt"), dtype=np.int32)
        ref = np.array(_ints(ROOT / "vectors" / f"{name}_out.txt"), dtype=np.int64)
        if two_d:
            x = x.reshape(-1, 8, 8)
        X, _ = runner(models[mname][0], x, e["w"])
        if two_d:
            X = np.swapaxes(X, -1, -2).reshape(len(X), -1)
        res.append({"set": name, "model": mname, "frames": len(x), "words": int(ref.size),
                    "ok": bool(np.array_equal(np.asarray(X, dtype=np.int64), ref))})
    return res


def ort_runner():
    try:
        import onnxruntime as ort
    except ImportError:
        return None
    so = ort.SessionOptions()
    so.log_severity_level = 3
    cache = {}

    def run(model, x, w):
        key = id(model)
        if key not in cache:
            cache[key] = ort.InferenceSession(P.dumps(model), so, providers=["CPUExecutionProvider"])
        X, Xd = cache[key].run(None, {"x": np.asarray(x, dtype=np.int32), "W": np.array(w, dtype=np.int64)})
        return X, Xd
    run.version = ort.__version__
    return run


# ============================================================================ HDF5
def table(rows, keep=None) -> dict:
    """Rows (dicts) -> one dataset per column (numbers as float64 / int64, NaN for none; text as
    strings; nested values as JSON strings)."""
    rows = list(rows)
    if not rows:
        return {}
    keys = []
    for r in rows:
        for k in r:
            if k not in keys and (keep is None or k in keep):
                keys.append(k)
    out = {"attrs": {"rows": len(rows)}}
    for k in keys:
        vals = [r.get(k) for r in rows]
        if all(isinstance(v, bool) or v is None for v in vals) and any(isinstance(v, bool) for v in vals):
            out[k] = np.array([bool(v) for v in vals], dtype=np.int8)
        elif all(isinstance(v, (int, np.integer)) and not isinstance(v, bool) for v in vals):
            out[k] = np.array(vals, dtype=np.int64)
        elif all(isinstance(v, (int, float, np.integer, np.floating)) or v is None for v in vals) and \
                not all(v is None for v in vals):
            out[k] = np.array([np.nan if v is None else float(v) for v in vals], dtype=np.float64)
        elif all(isinstance(v, str) for v in vals):
            out[k] = vals
        else:
            out[k] = [json.dumps(v, sort_keys=True) if not isinstance(v, str) else v for v in vals]
    return out


def terms(t) -> np.ndarray:
    return np.array([[int(sh), int(sg)] for sh, sg in t], dtype=np.int64).reshape(-1, 2)


def dct_matrix(M: int) -> np.ndarray:
    n = np.arange(M)
    C = np.sqrt(2.0 / M) * np.cos(np.pi * (2 * n[None, :] + 1) * n[:, None] / (2 * M))
    C[0] /= np.sqrt(2.0)
    return C


def transform_group(model, M: int, mode: str) -> dict:
    A = E.linear(model, M)
    C = dct_matrix(M)
    err = A - C
    limit = 10 * math.log10(float(np.sum(C ** 2)) / float(np.sum(err ** 2)))
    return {"attrs": {"description": "dct: the orthonormal DCT-II matrix C (X = C x); effective: the linear map the "
                                     f"processor realises with {MODE_NAME[mode]}, every rounding replaced by an exact "
                                     "scaling (from the ONNX graph, scripts/modelfiles/evaluate.py), on the orthonormal "
                                     "scale; error = effective - dct",
                      "processor_gain": 1 / math.sqrt(M / 4), "sqnr_limit_db": limit,
                      "max_abs_error": float(np.abs(err).max())},
            "dct": C, "effective": A, "error": err}


def rotation_units(mode: str) -> dict:
    out = {}
    cons = EV["constants"][mode]
    for r in cons["rotations"]:
        g = {"attrs": {k: v for k, v in r.items() if not isinstance(v, list)}}
        g["attrs"]["inputs"] = np.array(r["inputs"])
        g["attrs"]["outputs"] = np.array(r["outputs"])
        g["rsu_terms"] = terms(r["rsu_terms_list"])
        g["rsd_re_terms"] = terms(r["rsd_re_list"])
        g["rsd_im_terms"] = terms(r["rsd_im_list"])
        out[r["name"]] = g
    out["attrs"] = {"description": "COR.k of the shared rotation unit: radius scale-up U (terms: shift, sign; "
                                   "value sum sign 2^-shift), Gaussian-integer rotation a + jb, radius scale-down D "
                                   "of the real and imaginary outputs, then rounding half to even by G + E bits",
                    "G": cons["G"], "E": cons["E"], "S2": cons["S2"],
                    "ss2_terms": terms(cons["ss2"]["terms_list"] if isinstance(cons["ss2"], dict) else cons["ss2"]),
                    "ss2_value": cons["ss2"]["value"] if isinstance(cons["ss2"], dict) else float("nan")}
    return out


def unit16(mode: str) -> dict:
    from pdct import core16
    out = {"attrs": {"description": "the 16-point processor's rotation units: unit A (O1-O4, the 8-point DCT-IV) and "
                                    "unit B (COR.1-COR.3 of its even 8-point part)"}}
    for unit, m in core16.MODES16[mode].items():
        g = {"attrs": {"G": m.G, "E": m.E, "S2": m.S2}, "ss2_terms": terms(m.ss2)}
        for key, r in m.rotations.items():
            name = key if isinstance(key, str) else f"COR.{key}"
            g[name] = {"attrs": {"a": r.a, "b": r.b, "angle": r.angle, "realised_angle": r.realised_angle,
                                 "gain_needed": r.gain, "realised_gain_re": r.realised_gain("re"),
                                 "realised_gain_im": r.realised_gain("im")},
                       "rsu_terms": terms(r.rsu), "rsd_re_terms": terms(r.rsd_re), "rsd_im_terms": terms(r.rsd_im)}
        out[f"unit_{unit}"] = g
    return out


def table_unit(u: dict, stats: dict | None) -> dict:
    n = len(u["shifts"])
    sig = np.array([[1 if c == "+" else -1 for c in e[3]] if e[3] else [0] * n for e in u["entries"]],
                   dtype=np.int8).reshape(len(u["entries"]), n)
    g = {"attrs": {"name": u["name"], "gain": u["gain"], "G": u["G"], "E": u["E"], "shifts": np.array(u["shifts"]),
                   "description": "entry k multiplies the k-th complex word of the period: kind (rot: micro-rotations; "
                                  "pass: x 1; j: x j), target angle, quadrant q (x j^q first), directions sigma[k, s] "
                                  "of the micro-rotations by 2^-s +- j (+1: P - rnd(Q >> s), Q + rnd(P >> s)), then "
                                  "scale-down D and rounding half to even by G + E; sigma = 0 for the x 1 and x j entries, which skip "
                                  "the micro-rotations"},
         "kind": [e[0] for e in u["entries"]], "angle": np.array([e[1] for e in u["entries"]]),
         "quadrant": np.array([e[2] for e in u["entries"]], dtype=np.int8), "sigma": sig,
         "U_terms": terms(u["U"]), "D_terms": terms(u["D"])}
    if stats:
        g["attrs"].update({k: v for k, v in stats.items() if k in ("max_angle_err", "rms_angle_err", "gain_err",
                                                                   "rom_bits", "rotations", "U", "D", "n")})
    return g


def dct4_group(N: int, mode: str) -> dict:
    p = next(p for p in EV["plans"] if p["N"] == N and p["mode"] == mode)
    st = {u["unit"]: u for u in EV["table_units"] if u["dct4"] == N and u["mode"] == mode}
    g = {"attrs": {"description": f"DCT-IV unit of {N} points: c_m = d(2m) - j d({N}-1-2m); stage A; table unit "
                                  f"{p['unit_a']['name']}; two {N // 4}-point FFTs; table unit {p['unit_p']['name']}; "
                                  "Y(2l) = Re, Y(N-1-2l) = Im",
                   "post_l": np.array(p["post_l"])},
         p["unit_a"]["name"]: table_unit(p["unit_a"], st.get(p["unit_a"]["name"])),
         p["unit_p"]["name"]: table_unit(p["unit_p"], st.get(p["unit_p"]["name"]))}
    fft = {"attrs": {"description": "FFT stages in order: span of the butterfly, twiddle kind (none, triv: x 1 / x j, "
                                    "p4: the W8 pair unit, trot: a table unit), table of the fixed twiddles"},
           "span": np.array([s["span"] for s in p["stages"]]),
           "twiddle": [s["twiddle"] for s in p["stages"]]}
    for i, s in enumerate(p["stages"]):
        if s["table"]:
            fft[f"table_{i}"] = [str(t) for t in s["table"]]
        if s["unit"]:
            g[s["unit"]["name"]] = table_unit(s["unit"], st.get(s["unit"]["name"]))
    g["fft"] = fft
    return g


def stage1_maps(M: int) -> dict:
    from pdct import stream
    out = {"attrs": {"description": "stage 1 of every K-point part: the single-port memory address of position p in "
                                    "the two alternating frames (identity; p even: p, p odd: K/2 - p)"}}
    K = M
    while K >= 32:
        f = stream.Fold(K, False)
        out[f"K{K}"] = np.array([[f.amap(fr, p) for p in range(K // 2)] for fr in (0, 1)], dtype=np.int64)
        K //= 2
    return out


def schedule(M: int, mode: str) -> dict:
    from pdct import stream
    pr = stream.Processor(M, 8, mode)
    names = list(pr.leaves)
    seq = []
    for c in range(M * 6):
        r = pr.tick(0)
        seq.append(-1 if r is None else names.index(next(n for n, nd in pr.leaves.items() if nd is r[0])))
    return {"attrs": {"description": "index of the leaf enabled on each clock (two frames in the steady state), "
                                     "leaves in the order of 'leaf_names'"},
            "leaf_names": names, "leaf_per_clock": np.array(seq[M * 3:M * 5], dtype=np.int8)}


def architecture(M: int, mode: str) -> dict:
    a = {"attrs": {"description": processor_doc(M, mode, False).split(" Inputs:")[0]}}
    imp = EV["implementation"]
    a["pipeline8"] = {"attrs": {"description": "the 8-point pipeline (every processor's 8-point core): four stages, "
                                               "their start clock, latency, output order and storage"},
                      **table(imp["stages"])}
    a["registers8"] = {k: table(v) for k, v in imp["registers"].items() if k.startswith(mode)}
    a["adders8"] = table(imp["adders"][mode])
    a["rotation_units8"] = rotation_units(mode)
    if M == 8 and EV.get("compact"):
        a["compact8"] = compact(mode)
    if M >= 16:
        a["units16"] = unit16(mode)
    if M >= 32:
        N = M // 2
        while N >= 16:
            a[f"dct4_{N}"] = dct4_group(N, mode)
            N //= 2
        a["stage1_address_maps"] = stage1_maps(M)
    return a


def compact(mode: str) -> dict:
    """The compact architecture of the RTL (ARCH = 1): schedule of stage 4, registers, adder row, control store."""
    c = EV["compact"]
    g = {"attrs": {"description": "compact architecture, the default of the RTL: the same words on the same clocks with one real rotation output per clock; "
                                  "schedule: phase of the counter, output X(k), rotation, operand registers and stage-3 nodes (x\u2034), sign of B, sign of the result"},
         "schedule": table(c["operands"]), "registers": {k: table(v) for k, v in c["registers"].items() if k.startswith(mode)},
         "adder_bits_w8": np.array(c["adder_bits_w8"][mode], dtype=np.int64)}
    if mode == "paper":
        g["control_store"] = table([{"signal": n, **{f"c{i}": b for i, b in enumerate(v)}} for n, v in c["control"].items()])
    return g


def evaluation(M: int, mode: str) -> dict:
    """Stored results of experiments/ that belong to this processor and constant set."""
    X = EV.get("experiments")
    if not X or M not in (8, 16):
        return {}
    g = {"attrs": {"status": "measured with open tools or on public data by the scripts in experiments/; docs/evaluation.md"}}
    if M == 8:
        rows = lambda key: [r for r in X[key] if r.get("mode") == mode and r.get("design", "compact") in ("compact", "fig5", "2-D compact", "2-D fig5")]    # noqa: E731
        for name, key, text in (("synthesis", "synthesis", "LUT, FF and carry cells after synthesis with Yosys for the 7-series, out of context"),
                                ("place_route", "place_route", "clock in MHz (median, lowest, highest placement seed) and logic cells after nextpnr"),
                                ("standard_cells", "asic", f"{X['asic_library']}: gate equivalents, flip-flops, energy per sample in pJ at {X['asic_clock_mhz']:.0f} MHz"),
                                ("fault_coverage", "faults", "stuck-at faults of the gate-level netlist and how many each test finds")):
            t = table(rows(key))
            if t:
                t["attrs"]["description"] = text
                g[name] = t
        jp = table([r for r in X["jpeg"]["rows"] if r["transform"].startswith(f"processor, {mode}")])
        jp["attrs"]["description"] = "the processor as the DCT of a JPEG encoder, 24 Kodak pictures: averages at the quality factors, difference to double precision"
        jp["quality"] = np.array(X["jpeg"]["quality"], dtype=np.int64)
        g["jpeg"] = jp
    g["bsd100"] = table([r for r in X["bsd100"] if r["n"] == M and r["mode"] == mode])
    g["bsd100"]["attrs"]["description"] = "100 pictures of BSD-100 through the 2-D processor: mean SSIM, PSNR, and the SSIM that the paper reports (quoted)"
    return g


def timing(M: int, mode: str) -> dict:
    if M == 8:
        return {"attrs": {"latency_clocks": EV["implementation"]["latency"],
                          "latency_2d_clocks": EV["implementation"]["latency_2d"],
                          "description": "enabled clocks from x0 to X0 (8-point pipeline; the 8 x 8 processor)"}}
    r = next((r for r in EV.get("timing", []) if r["n"] == M and r["mode"] == mode), None)
    if r is None:
        return {"attrs": {"description": f"no cycle model of the {M}-point processor in this repository: per-frame "
                                         "models (Python, MATLAB, HLS one frame per call); the paper's measured design "
                                         "is quoted under fpga/"}}
    g = {"attrs": {"latency_clocks": r["latency"], "output_memory_frames": r["banks"],
                   "description": "enabled clocks from x0 to X0; frames held by the output memory; leaves: share of "
                                  "the clocks (frame of M), latency, first output word and output index of each leaf"},
         "leaves": table([{"leaf": k, **v} for k, v in r["leaves"].items()])}
    g["schedule"] = schedule(M, mode)
    return g


def operations(b) -> dict:
    rows = [{"scope": s, "operation": op, "count": n} for s, c in sorted(b.ops.items()) for op, n in sorted(c.items())]
    t = table(rows)
    t["attrs"]["description"] = ("operations of the traced graph by place in the architecture: add, sub, neg, shl<k> "
                                 "(wiring), mul (constant Gaussian-integer products), rno1/rno<s>/rne<s>/rnd<s> "
                                 "(rounding), align (input alignment)")
    return t


def fpga(M: int, mode: str) -> dict:
    f = EV.get("fpga")
    if M in (8, 16):
        p = EV["paper"]
        col = p["table3_columns"]
        row = p["table3" if M == 8 else "table4"]["Proposed"]
        g = {"attrs": {"status": "measured by the paper (quoted), Table " + ("3" if M == 8 else "4"),
                       "device": p["device"], "tool": p["tool"], "word_length": p["wl_tables_3_4"]}}
        g["attrs"].update({c: v for c, v in zip(col, row)})
        return g
    if not f:
        return {}
    rows = [r for r in f["rows"] if r["M"] == M and r["mode"] == mode]
    flat = []
    for r in rows:
        d = {k: v for k, v in r.items() if not isinstance(v, dict)}
        d.update({f"{k}_low": v for k, v in r["low"].items()})
        d.update({f"{k}_high": v for k, v in r["high"].items()})
        flat.append(d)
    g = {"attrs": {"status": "PROJECTED, NOT MEASURED: estimates from the paper's measured 8- and 16-point designs and "
                             "this repository's counts; <name>_low / <name>_high: the range over every combination of "
                             "the assumption ranges (docs/projection.md)",
                   "device": f["device"]["part"]},
         "projection": table(flat)}
    parts = [r for r in f["power_parts"] if r["M"] == M and r["mode"] == mode]
    if parts:
        g["power_parts"] = table(parts)
    return g


def resources(M: int, mode: str) -> dict:
    out = {}
    inv = [r for r in EV.get("inventory", []) if r["M"] == M and r["mode"] == mode]
    if inv:
        out["inventory"] = table(inv)
        out["inventory"]["attrs"]["description"] = ("this repository's count of the generated RTL, primitive by "
                                                    "primitive, before synthesis (not a measurement)")
    bd = EV.get("breakdown", {}).get(f"{M}_{mode}_w8")
    if bd:
        out["units_w8"] = table(bd)
    return out


def accuracy(M: int, mode: str) -> dict:
    a = {}
    rows = [r for r in EV["accuracy_1d"]["rows"] if r["n"] == M and r["mode"] == mode]
    if rows:
        a["sqnr_1d"] = table(rows)
        a["sqnr_1d"]["attrs"]["description"] = "SQNR (dB) of the 1-D transform on uniform random 8-bit frames"
    ph = [r for r in EV["photos"]["rows"] if r["n"] == M and r["mode"] == mode]
    if ph:
        a["photographs"] = table(ph)
        a["photographs"]["attrs"]["description"] = ("photographs through the 2-D processor, reconstructed by a "
                                                   "double-precision inverse DCT rounded to 8 bits")
    cp = [r for r in EV["compression"]["rows"] if r["n"] == M]
    if cp and mode == "paper":
        a["compression"] = table(cp)
        a["compression"]["attrs"]["description"] = "zig-zag zonal compression, the processor with the paper's constants"
    ld = [r for r in EV["ladder"]["rows"] if r["n"] == M and r.get("mode", "paper") == mode]
    if ld:
        a["ladder"] = table(ld)
    for key in ("switching", "range_scan"):
        rows = [r for r in (EV.get(key) or {}).get("rows", []) if r.get("n") == M and r.get("mode") == mode]
        if rows:
            a[key] = table(rows)
    return a


def h5_spec(M: int, mode: str, models: dict) -> dict:
    m1, b1 = models[f"pdct{M}_{mode}"]
    m2, _ = models[f"pdct2d{M}_{mode}"]
    d1, d2 = P.dumps(m1), P.dumps(m2)
    spec = {"attrs": {"title": f"{M}-point DCT processor, {MODE_NAME[mode]}: model file",
                      "paper": f"{CIT['authors']}. {CIT['title']}. {CIT['journal']} {CIT['volume']}, {CIT['article']} ({CIT['year']})",
                      "doi": CIT["doi"], "repository": REPO, "base_repository": BASE,
                      "transform_size": M, "constant_set": mode,
                      "word_format": "two's complement W-bit words, F = W - 9 fraction bits (2-D outputs: W - 10)",
                      "output_gain": f"orthonormal DCT / sqrt({M}/4)",
                      "onnx_files": [f"onnx/pdct{M}_{mode}.onnx", f"onnx/pdct2d{M}_{mode}.onnx", f"onnx/dct{M}_reference.onnx"],
                      "source_sha256": SOURCE, "generator": "scripts/make_models.py", "license": "MIT",
                      "contents": "transform, architecture, timing, operations, resources, fpga, evaluation, accuracy, vectors, onnx; "
                                  "see docs/models.md"},
            "transform": transform_group(m1, M, mode),
            "architecture": architecture(M, mode),
            "timing": timing(M, mode),
            "operations": operations(b1),
            "resources": resources(M, mode),
            "fpga": fpga(M, mode),
            "evaluation": evaluation(M, mode),
            "accuracy": accuracy(M, mode),
            "vectors": vector_sets(M, mode),
            "onnx": {"attrs": {"description": "the ONNX graphs of this processor, byte for byte as in models/onnx "
                                              "(load with onnxruntime.InferenceSession(bytes(f['onnx/model_1d'][()])))",
                               "file_1d": f"pdct{M}_{mode}.onnx", "file_2d": f"pdct2d{M}_{mode}.onnx",
                               "sha256_1d": hashlib.sha256(d1).hexdigest(), "sha256_2d": hashlib.sha256(d2).hexdigest(),
                               "nodes_1d": len(m1.graph.node), "nodes_2d": len(m2.graph.node),
                               "functions": sorted(f.name for f in m1.functions), "opset": trace.OPSET,
                               "ir_version": 8},
                     "model_1d": np.frombuffer(d1, dtype=np.uint8), "model_2d": np.frombuffer(d2, dtype=np.uint8)}}
    for k in ("resources", "fpga", "evaluation", "vectors"):
        if not spec[k]:
            del spec[k]
    return spec


# ============================================================================ index (models/README.md)
def _kind_text(v) -> str:
    if isinstance(v, H.Dataset):
        v = v.value
    if isinstance(v, (list, tuple)) and v and all(isinstance(x, str) for x in v):
        return f"string [{len(v)}]"
    a = np.asarray(v)
    return f"{a.dtype} [{' x '.join(str(d) for d in a.shape)}]" if a.shape else f"{a.dtype} scalar"


def layout(spec: dict, indent: str = "") -> list[str]:
    """The tree of a spec: groups (name/), datasets (type [shape]) and attribute names (@ ...)."""
    out = []
    names = sorted(k for k, v in (spec.get("attrs") or {}).items() if v is not None)
    if names:
        line, rows = indent + "@ ", []
        for n in names:
            if len(line) + len(n) > 104 and line.strip() != "@":
                rows.append(line.rstrip(", "))
                line = indent + "  "
            line += n + ", "
        rows.append(line.rstrip(", "))
        out += rows
    for k, v in spec.items():
        if k == "attrs":
            continue
        if isinstance(v, dict):
            out.append(f"{indent}{k}/")
            out += layout(v, indent + "    ")
        else:
            out.append(f"{indent}{k:<28s} {_kind_text(v)}")
    return out


def _functions_text(names) -> str:
    """rnd1 ... rnd15, rne22 ... rne24, rno1, rno14, rno15: runs of three or more shifts collapsed."""
    by = defaultdict(list)
    for n in names:
        k = n.rstrip("0123456789")
        by[k].append(int(n[len(k):]))
    out = []
    for k in sorted(by):
        s = sorted(by[k])
        i = 0
        while i < len(s):
            j = i
            while j + 1 < len(s) and s[j + 1] == s[j] + 1:
                j += 1
            out += [f"{k}{s[i]} … {k}{s[j]}"] if j - i >= 2 else [f"{k}{v}" for v in s[i:j + 1]]
            i = j + 1
    return ", ".join(out)


OP_CLASSES = ("adders", "shifts", "products", "rno1", "rno", "rne", "rnd", "interface")


def graph_ops(m) -> Counter:
    """Nodes of a processor graph by what they are in the hardware: adders (Add, Sub, Neg), wiring
    shifts (Mul by 2^k), Gaussian-integer products (Mul by a constant), rounding calls by kind, and
    the interface (input words, input alignment, output packing and scaling)."""
    c = Counter()
    for n in m.graph.node:
        parts = n.name.split("/")[:-1]
        if not parts or parts[0] in ("input", "output") or "align" in parts:
            c["interface"] += 1
        elif n.domain == trace.DOMAIN:
            c["rno1" if n.op_type == "rno1" else n.op_type.rstrip("0123456789")] += 1
        elif n.op_type in ("Add", "Sub", "Neg"):
            c["adders"] += 1
        elif n.op_type == "Mul":
            c["shifts" if "/shl" in n.name else "products"] += 1
        else:
            c["other"] += 1
    return c


def _set_key(name: str):
    head, _, w = name.rpartition("_w")
    return (head, int(w))


def index_md(models: dict, h5: dict, replays: list[dict]) -> str:
    big = max((M for M in SIZES), default=8)
    L = ["# Model files", "",
         "ONNX graphs and HDF5 files of every processor of this repository, written by `scripts/make_models.py` from "
         "the bit-accurate Python models (`python/pdct`) and the build record (`artifact/data/evidence.json`). What "
         "the files hold, the interface of the graphs, the layout of the HDF5 files, examples and the checks: "
         "[docs/models.md](../docs/models.md).", "",
         "This index is written by the generator; `python scripts/make_models.py --check` fails when the index, a "
         "graph or an HDF5 file differs from what the current sources give.", "",
         f"## ONNX graphs (`onnx/`), opset {trace.OPSET}, IR version 8, local functions in domain `{trace.DOMAIN}`", "",
         "| file | graph | nodes | local functions | bytes | SHA-256 (first 16) |",
         "|---|---|---:|---|---:|---|"]

    def order(name):
        ref = "reference" in name
        two = "2d" in name
        M = int("".join(ch for ch in name.split("_")[0] if ch.isdigit()).lstrip("2") or 0) if not two else \
            int(name.split("_")[0].replace("pdct2d", "").replace("dct2d", ""))
        return (ref, two, M, name)
    for name in sorted(models, key=order):
        m, _ = models[name]
        d = P.dumps(m)
        meta = dict((p.key, p.value) for p in m.metadata_props)
        fns = _functions_text(f.name for f in m.functions)
        L.append(f"| `{name}.onnx` | {meta.get('title', '')} | {len(m.graph.node):,} | {fns or '-'} | "
                 f"{len(d):,} | `{hashlib.sha256(d).hexdigest()[:16]}` |")
    L += ["", "### What the processor graphs contain", "",
          "Nodes by what they are in the hardware: adders and subtracters (`Add`, `Sub`, `Neg`), wiring shifts "
          "(`Mul` by 2^k, named `shl<k>`), Gaussian-integer products (`Mul` by an integer constant of a rotation "
          "unit), the calls of each kind of rounding function, and the interface (input words and their alignment to "
          "W, output packing and scaling). The adders, shifts and products are those of the bit-accurate model; "
          "in hardware each product by a constant is a shift-add network with the same integer result.", "",
          "| graph | nodes | adders | wiring shifts | Gaussian-integer products | rno1 | rno<s> | rne<s> | rnd<s> | "
          "interface |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name in sorted((n for n in models if n.startswith("pdct")), key=order):
        c = graph_ops(models[name][0])
        if c["other"]:
            raise ValueError(f"{name}: nodes outside the classes: {c['other']}")
        L.append(f"| `{name}` | {len(models[name][0].graph.node):,} | "
                 + " | ".join(f"{c[k]:,}" for k in OP_CLASSES) + " |")
    L += ["", "## HDF5 files (`h5/`)", "",
          "| file | processor | groups | vector sets | content SHA-256 (first 16) |", "|---|---|---|---|---|"]
    for name in sorted(h5, key=lambda n: (int(n[4:].split("_")[0]), n)):
        spec = h5[name]
        groups = ", ".join(k for k in spec if k != "attrs")
        sets = ", ".join(sorted(spec.get("vectors", {}), key=_set_key)) or "-"
        L.append(f"| `{name}.h5` | {spec['attrs']['title'].replace(': model file', '')} | {groups} | {sets} | "
                 f"`{H.content_digest(spec)[:16]}` |")
    L += ["", "The content SHA-256 is the root attribute `content_sha256` of each file: a digest of the names, types, "
              "shapes and values of every group, dataset and attribute, independent of chunking, compression and the "
              "HDF5 library version (`scripts/modelfiles/hdf5.py`).", "",
          "## Golden vector sets replayed through the graphs", "",
          "Before it writes anything the generator runs every set through the graphs in ONNX Runtime and in the "
          "repository's NumPy interpreter of the graphs (`scripts/modelfiles/evaluate.py`) and requires every output "
          "word to equal the golden file.", "",
          "| vector set | graph | W | frames | output words |", "|---|---|---:|---:|---:|"]
    for r in replays:
        L.append(f"| `{r['set']}` | `{r['model']}.onnx` | {EV['vectors']['sets'][r['set']]['w']} | {r['frames']} | "
                 f"{r['words']:,} |")
    L += [f"| **total** | | | {sum(r['frames'] for r in replays):,} | {sum(r['words'] for r in replays):,} |", "",
          f"## Layout of `h5/pdct{big}_paper.h5`", "",
          "Groups end in `/`; datasets show their type and shape; `@` lists the attributes of the group above. "
          "The other files have the same layout with the parts that exist for their size.", "", "```"]
    L += layout(h5[f"pdct{big}_paper"])
    L += ["```", ""]
    return "\n".join(L)


# ============================================================================ main
def build_all():
    models = onnx_models()
    h5 = {f"pdct{M}_{mode}": h5_spec(M, mode, models) for M in SIZES for mode in MODES}
    return models, h5


def manifest(models, h5, replays) -> dict:
    files = []
    for name, (m, _) in sorted(models.items()):
        d = P.dumps(m)
        files.append({"file": f"onnx/{name}.onnx", "bytes": len(d), "sha256": hashlib.sha256(d).hexdigest(),
                      "nodes": len(m.graph.node), "functions": len(m.functions),
                      "description": dict((p.key, p.value) for p in m.metadata_props).get("title", "")})
    for name, spec in sorted(h5.items()):
        files.append({"file": f"h5/{name}.h5", "content_sha256": H.content_digest(spec),
                      "description": spec["attrs"]["title"]})
    return {"generator": "scripts/make_models.py", "source_sha256": SOURCE, "repository": REPO,
            "onnx": {"ir_version": 8, "opset": trace.OPSET, "domain": trace.DOMAIN},
            "files": files, "vector_replay": replays}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    models, h5 = build_all()
    run = ort_runner()
    replays = {"onnxruntime": (replay(models, run), run.version) if run else None,
               "numpy_interpreter": replay(models, E.run)}
    rep = {"onnxruntime_version": replays["onnxruntime"][1] if run else None,
           "onnxruntime": replays["onnxruntime"][0] if run else [],
           "numpy_interpreter": replays["numpy_interpreter"]}
    bad = [r["set"] for r in rep["onnxruntime"] + rep["numpy_interpreter"] if not r["ok"]]
    if a.check:
        problems = []
        for name, (m, _) in models.items():
            p = OUT / "onnx" / f"{name}.onnx"
            if not p.exists() or p.read_bytes() != P.dumps(m):
                problems.append(str(p.relative_to(ROOT)))
        for name, spec in h5.items():
            p = OUT / "h5" / f"{name}.h5"
            want = H.content_digest(spec)
            if not p.exists():
                problems.append(str(p.relative_to(ROOT)))
                continue
            stored, recomputed = H.file_digest(p)
            if stored != want or recomputed != want:
                problems.append(str(p.relative_to(ROOT)))
        idx = OUT / "README.md"
        if not idx.exists() or idx.read_text(encoding="utf-8") != index_md(models, h5, rep["numpy_interpreter"]):
            problems.append("models/README.md")
        old = json.loads((OUT / "manifest.json").read_text()) if (OUT / "manifest.json").exists() else None
        new = manifest(models, h5, rep)
        if old is None or {k: v for k, v in old.items() if k != "vector_replay"} != \
                {k: v for k, v in new.items() if k != "vector_replay"}:
            problems.append("models/manifest.json")
        for r in rep["onnxruntime"] or rep["numpy_interpreter"]:
            print(f"{r['set']:16s} {r['model']:18s} {r['words']:6d} words  {'PASS' if r['ok'] else 'FAIL'}")
        if problems or bad:
            print("out of date or failing:", ", ".join(problems + bad))
            return 1
        print(f"models up to date: {len(models)} ONNX graphs, {len(h5)} HDF5 files; every vector set reproduced "
              f"({'ONNX Runtime ' + rep['onnxruntime_version'] + ' and ' if run else ''}the NumPy interpreter)")
        return 0
    if bad:
        print("vector sets failing:", bad)
        return 1
    (OUT / "onnx").mkdir(parents=True, exist_ok=True)
    (OUT / "h5").mkdir(parents=True, exist_ok=True)
    for name, (m, _) in models.items():
        (OUT / "onnx" / f"{name}.onnx").write_bytes(P.dumps(m))
    for name, spec in h5.items():
        H.write(OUT / "h5" / f"{name}.h5", spec)
    (OUT / "manifest.json").write_text(json.dumps(manifest(models, h5, rep), indent=1) + "\n")
    (OUT / "README.md").write_text(index_md(models, h5, rep["numpy_interpreter"]), encoding="utf-8")
    print(f"wrote {len(models)} ONNX graphs and {len(h5)} HDF5 files to models/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
