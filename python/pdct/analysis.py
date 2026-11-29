"""Experiments: word-length sweeps, range checks, photographs at several sizes, compression,
the resolution ladder, implementation inventory and switching activity of the pipeline.

Every function returns plain lists and dicts (JSON-serialisable); ``evidence.collect`` runs
them all for the results page and ``scripts/report.py`` prints them as docs/results.md.
"""
from __future__ import annotations

import itertools

import numpy as np

from . import core8, core16, dct2d, images, pipeline8, reference, rotator
from .core8 import Config
from .pipeline2d import LATENCY_2D

WS = tuple(range(8, 17))
WS_IMG = (8, 10, 12, 14, 16)
MODES = rotator.MODE_NAMES

#: numbers quoted from the paper (Khalili Sadaghiani & Forouzandeh, JRTIP 20:49, 2023)
PAPER = {
    "device": "Artix-7 XC7A25T", "tool": "Vivado 2019.1", "wl_tables_3_4": 8, "dataset": "BSD-100",
    "table3": {  # 8-point: DSP, LUT, FF, latency (clocks), throughput (Msps), frequency (MHz), power (mW), PDP
        "[1]": [0, 377, 431, 53, 141, 264, 97, 5141], "[2]": [22, 531, 502, 72, 138, 328, 145, 10440],
        "[3]": [0, 522, 477, 51, 143, 249, 106, 5406], "[4]": [12, 421, 406, 55, 131, 254, 105, 5775],
        "[5]": [0, 528, 530, 74, 186, 303, 141, 10434], "[6]": [0, 508, 548, 58, 166, 310, 131, 7598],
        "[8]": [0, 409, 533, 52, 145, 262, 105, 5460], "Proposed": [0, 352, 440, 51, 154, 256, 80, 4080]},
    "table4": {  # 16-point
        "[1]": [0, 464, 612, 94, 133, 213, 129, 12126], "[2]": [48, 710, 721, 123, 140, 263, 259, 31857],
        "[3]": [0, 652, 663, 88, 135, 220, 198, 17424], "[4]": [28, 505, 631, 101, 120, 231, 217, 21917],
        "[5]": [0, 1005, 941, 130, 205, 240, 227, 29510], "[6]": [0, 698, 874, 108, 149, 239, 189, 20412],
        "[8]": [0, 634, 781, 97, 139, 202, 166, 16102], "Proposed": [0, 468, 621, 89, 147, 198, 112, 9968]},
    "table3_columns": ["DSP", "LUT", "FF", "latency_clk", "throughput_msps", "f_mhz", "power_mw", "pdp"],
    "table5": {  # hardware utilisation factor: 8-point LUT, FF; 16-point LUT, FF
        "[1]": [0.86, 0.93, 0.71, 0.79], "[2]": [0.64, 0.79, 0.56, 0.83], "[3]": [0.68, 0.86, 0.66, 0.91],
        "[4]": [0.75, 0.92, 0.65, 0.83], "[5]": [0.83, 1.02, 0.51, 0.94], "[6]": [0.77, 0.86, 0.69, 0.76],
        "[8]": [0.83, 0.77, 0.71, 1.0], "Proposed": [1, 1, 1, 1]},
    "wl": [8, 10, 12, 14, 16],
    "table6": {  # average SSIM on BSD-100, 8-point, without compression
        "[1]": [0.706, 0.771, 0.842, 0.908, 0.984], "[2]": [0.707, 0.770, 0.835, 0.896, 0.973],
        "[3]": [0.710, 0.777, 0.842, 0.906, 0.975], "[4]": [0.701, 0.768, 0.833, 0.892, 0.969],
        "[5]": [0.698, 0.762, 0.831, 0.906, 0.975], "[6]": [0.700, 0.762, 0.826, 0.894, 0.966],
        "[8]": [0.704, 0.773, 0.840, 0.904, 0.977], "Proposed": [0.746, 0.808, 0.865, 0.911, 0.994]},
    "table7": {  # 16-point
        "[1]": [0.729, 0.790, 0.855, 0.919, 0.987], "[2]": [0.718, 0.786, 0.848, 0.914, 0.981],
        "[3]": [0.720, 0.789, 0.854, 0.918, 0.983], "[4]": [0.714, 0.781, 0.843, 0.912, 0.977],
        "[5]": [0.710, 0.803, 0.859, 0.919, 0.978], "[6]": [0.718, 0.780, 0.842, 0.913, 0.971],
        "[8]": [0.714, 0.789, 0.852, 0.917, 0.979], "Proposed": [0.755, 0.820, 0.876, 0.928, 0.995]},
    "table1": {  # micro-rotations of the 8-point unit
        "angle": ["-pi/16", "pi/8", "3pi/16"], "gaussian": ["10 - j2", "50 + j21", "50 + j33"],
        "radius_error": [0.001, 0.005, 0.007], "rot_reg": [2, 2, 2], "rot_shift_number": [3, 6, 5],
        "rot_shift_size": [4, 16, 15], "rot_adders": [2, 5, 4], "rot_mux": [3, 4, 5],
        "radius": [10, 54, 60], "rs_shift_number": [2, 4, 4], "rs_shift_size": [4, 12, 14], "rs_adders": [2, 5, 6]},
    "table2": {  # micro-rotations of the 16-point units
        "angle_pi32": [1, 2, 3, 4, 5, 6, 7],
        "gaussian": ["10 + j", "10 + j2", "10 + j3", "50 + j21", "50 + j27", "50 + j33", "50 + j41"],
        "radius_error": [0.002, 0.001, 0.004, 0.005, 0.004, 0.007, 0.011],
        "radius": [10, 10, 10, 60, 56, 60, 62]},
    "latency_stage4": 23, "stage4_delay_lines": [21, 17], "stage2_feedback": 3, "stage3_feedback": 2,
    "stage1_lines": [7, 1],
}


def sqnr_db(ref, approx) -> float:
    ref, approx = np.asarray(ref, float), np.asarray(approx, float)
    return float(10 * np.log10((ref ** 2).sum() / ((approx - ref) ** 2).sum()))


# ============================================================================ 1-D accuracy
def accuracy_1d(n_inputs: int = 20000, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    x8 = rng.integers(-128, 128, (n_inputs, 8))
    x16 = rng.integers(-128, 128, (n_inputs // 2, 16))
    r8, r16 = reference.dct(x8), reference.dct(x16)
    rows = []
    for n, x, r, fn in ((8, x8, r8, core8.dct8_approx), (16, x16, r16, core16.dct16_approx)):
        for mode in MODES:
            for w in WS:
                y = fn(x, Config(w=w, mode=mode))
                rows.append({"n": n, "mode": mode, "w": w, "sqnr": sqnr_db(r, y),
                             "rms": float(np.sqrt(np.mean((y - r) ** 2)))})
            y = fn(x, Config(w=24, mode=mode))
            per = [sqnr_db(r[:, k], y[:, k]) if np.any(y[:, k] != r[:, k]) else None for k in range(n)]
            rows.append({"n": n, "mode": mode, "w": 24, "sqnr": sqnr_db(r, y), "per_output": per,
                         "rms": float(np.sqrt(np.mean((y - r) ** 2)))})
    return {"inputs": n_inputs, "rows": rows}


# ============================================================================ range
def near_corner(n: int, k: int = 4) -> np.ndarray:
    vals = np.array([-128, -127, 126, 127])
    return vals[np.array(list(itertools.product(range(k), repeat=n)))] if n == 8 else None


def overflow_scan(n_random: int = 4000, seed: int = 0) -> dict:
    """Largest magnitude of every node, against the W-bit range (8 and 16 points)."""
    rng = np.random.default_rng(seed)
    x8 = np.concatenate([near_corner(8), rng.integers(-128, 128, (n_random, 8))])
    v = np.array([-128, -127, 126, 127])
    x16 = np.concatenate([v[rng.integers(0, 4, (60000, 16))], rng.integers(-128, 128, (n_random, 16)),
                          np.full((1, 16), -128), np.full((1, 16), 127), np.tile([127, -128], 8)[None]])
    rows = []
    for n, x, fn in ((8, x8, core8.dct8_fixed), (16, x16, core16.dct16_fixed)):
        for mode in MODES:
            for w in WS:
                tr = {}
                fn(x, Config(w=w, mode=mode), trace=tr)
                lo, hi = -(1 << (w - 1)), (1 << (w - 1)) - 1
                worst, bad, extra = 0.0, 0, 0
                nodes = 0
                for key, vals in tr.items():
                    if key.startswith("COR."):
                        continue
                    for a in vals:
                        nodes += 1
                        mx = max(int(a.max()), -int(a.min()))
                        if key == "odd_s5_diff":       # internal sums of stage 5 (W + 1 bits)
                            extra = max(extra, mx / (1 << (w - 1)))
                            continue
                        worst = max(worst, mx / (1 << (w - 1)))
                        bad += int(a.max() > hi or a.min() < lo)
                rows.append({"n": n, "mode": mode, "w": w, "inputs": int(len(x)), "nodes": nodes,
                             "failures": bad, "max_fill": worst,
                             "stage5_internal_fill": extra if n == 16 else None})
    return {"rows": rows}


# ============================================================================ photographs
def _image_metrics(img, w, mode, n) -> dict:
    c = dct2d.image_coefficients(img, w, mode, n)
    rec = dct2d.reconstruct(c, img.shape)
    out = np.clip(np.round(rec), 0, 255)
    ref = dct2d.image_coefficients(img, None, n=n)
    ps = dct2d.psnr(img, out)
    return {"psnr": None if ps == float("inf") else ps, "exact": ps == float("inf"),
            "ssim": dct2d.ssim(img, out), "coef_err_rms": float(np.sqrt(np.mean((c - ref) ** 2)))}


def photos(ws=WS_IMG) -> dict:
    """Every native-size photograph through both 2-D processors (no compression): PSNR and SSIM
    of the reconstruction (double-precision inverse DCT, rounded to 8 bits)."""
    rows = []
    for name in images.NATIVE:
        img = np.asarray(images.load(name))
        for n in (8, 16):
            for mode in MODES:
                for w in ws:
                    rows.append({"image": name, "shape": list(img.shape), "n": n, "mode": mode, "w": w,
                                 **_image_metrics(img, w, mode, n)})
    return {"images": [{"name": nm, "shape": list(images.load(nm).shape)} for nm in images.NATIVE], "rows": rows}


def compression(names=("camera", "chelsea", "coffee", "retina"), w: int = 12, mode: str = "paper") -> dict:
    """Zonal compression: keep the first k coefficients of the zig-zag scan of every block
    (64:k for 8 x 8, 256:k for 16 x 16), processor against double precision."""
    rows = []
    for name in names:
        img = np.asarray(images.load(name))
        for n, keeps in ((8, (1, 3, 6, 10)), (16, (1, 3, 6, 10))):
            hw = dct2d.image_coefficients(img, w, mode, n)
            fl = dct2d.image_coefficients(img, None, n=n)
            for k in keeps:
                m = dct2d.zonal_mask(n, k)
                rec_hw = np.clip(np.round(dct2d.reconstruct(hw * m, img.shape)), 0, 255)
                rec_fl = np.clip(np.round(dct2d.reconstruct(fl * m, img.shape)), 0, 255)
                rows.append({"image": name, "n": n, "keep": k, "ratio": f"{n * n}:{k}",
                             "psnr_hw": dct2d.psnr(img, rec_hw), "ssim_hw": dct2d.ssim(img, rec_hw),
                             "psnr_float": dct2d.psnr(img, rec_fl), "ssim_float": dct2d.ssim(img, rec_fl)})
    return {"w": w, "mode": mode, "rows": rows}


def frame_timing(shape, n: int = 8) -> dict:
    """Clocks of one frame through the 8 x 8 2-D processor at one pixel per clock."""
    h, w = shape
    hp, wp = h + (-h) % n, w + (-w) % n
    pixels = hp * wp
    return {"padded": [hp, wp], "blocks": pixels // (n * n), "pad_fraction": pixels / (h * w) - 1,
            "clocks_per_frame": pixels, "first_coefficient_clock": LATENCY_2D if n == 8 else None}


def resolution_ladder(ws=(8, 12, 16), mode: str = "paper") -> dict:
    rows = []
    for v in images.ladder():
        for n in (8, 16):
            for w in ws:
                rows.append({"source": v["source"], "size": v["size"], "shape": list(v["shape"]),
                             "scale": v["scale"], "n": n, "w": w, "mode": mode,
                             **_image_metrics(v["image"], w, mode, n), **frame_timing(v["shape"], n)})
    clocks = {"8-point (Table 3)": PAPER["table3"]["Proposed"][5], "16-point (Table 4)": PAPER["table4"]["Proposed"][5]}
    return {"mode": mode, "rows": rows, "paper_clock_mhz": clocks}


# ============================================================================ implementation
def register_inventory(w: int = 12, mode: str = "paper") -> list[dict]:
    """Every register of the 8-point pipeline with its width (pipeline8.State, rtl/pdct8_stage*.v)."""
    wid = rotator.widths(w, rotator.MODES[mode])
    s = pipeline8.State()
    rows = [
        (1, "L7", "top line: x0 waits for x7", len(s.L7), w), (1, "R1", "bottom line / differences", 1, w),
        (1, "R2", "x0 + x7", 1, w), (1, "O1", "stage output", 1, w), (1, "ph1", "controller", 1, 3),
        (2, "F4", "feedback line (pairs four apart)", 4, w), (2, "O2", "stage output", 1, w), (2, "ph2", "controller", 1, 3),
        (3, "L2", "feedback line (pairs two apart)", 2, w), (3, "Q1", "x'''1, x''5, x'''7", 1, w),
        (3, "Q2", "x'''4", 1, w), (3, "O3", "stage output", 1, w), (3, "ph3", "controller", 1, 3),
        (4, "DL", "input line, taps 1, 4, 7, 9", 9, w), (4, "PA", "after RSU (re, im)", 2, wid["rsu"]),
        (4, "kA, kB", "COR.k tags", 2, 2), (4, "PB", "after rotation (re, im)", 2, wid["rot"]),
        (4, "PC", "after RSD and rounding (re, im)", 2, w), (4, "RE", "real outputs, 2 clocks", 2, w),
        (4, "IM", "imaginary outputs, 6 clocks", 6, w), (4, "OUT", "output register", 1, w), (4, "ph4", "controller", 1, 3),
        (0, "fill, index", "output valid and X index", 1, 8)]
    return [{"stage": st, "name": nm, "role": role, "count": c, "bits": b, "total_bits": c * b}
            for st, nm, role, c, b in rows]


def adder_inventory(mode: str = "paper") -> list[dict]:
    """Adders and subtractors of the 8-point datapath (each W bits wide unless noted)."""
    m = rotator.MODES[mode]
    rot_rsu = max(len(r.rsu) for r in m.rotations.values()) - 1
    rot_core = max(len(rotator.csd(r.a)) + len(rotator.csd(r.b)) for r in m.rotations.values()) - 1
    rot_rsd = max(len(r.rsd_re) for r in m.rotations.values()) - 1
    return [
        {"stage": 1, "unit": "butterfly", "adders": 2, "note": "a + x, a - x"},
        {"stage": 2, "unit": "safe scaling \u00f72", "adders": 0, "note": "von Neumann: wiring and one OR gate"},
        {"stage": 2, "unit": "butterfly", "adders": 2, "note": ""},
        {"stage": 3, "unit": "safe scaling \u00f72", "adders": 0, "note": ""},
        {"stage": 3, "unit": "\u221a2/2 product", "adders": len(m.ss2) - 1 + 1, "note": f"{len(m.ss2)} terms, rounding increment"},
        {"stage": 3, "unit": "butterfly", "adders": 2, "note": ""},
        {"stage": 4, "unit": "RSU (re, im)", "adders": 2 * rot_rsu, "note": "shared by COR.1-3"},
        {"stage": 4, "unit": "Gaussian rotation (re, im)", "adders": 2 * rot_core, "note": "shared, k selects the terms"},
        {"stage": 4, "unit": "RSD (re, im)", "adders": 2 * rot_rsd, "note": "shared, signs included"},
        {"stage": 4, "unit": "rounding (re, im)", "adders": 2, "note": "round half to even"},
    ]


def toggle_activity(n_samples: int = 8192, seed: int = 0) -> dict:
    """Register bit toggles per clock of the 8-point pipeline (a switching-activity measure on the
    cycle model), for photograph rows and for uniform random samples."""
    rng = np.random.default_rng(seed)
    cam = np.asarray(images.load("camera"), dtype=np.int64) - 128
    photo = cam.reshape(-1)[: n_samples]
    rand = rng.integers(-128, 128, n_samples)
    rows = []
    for src, data in (("photo rows (camera)", photo), ("uniform random", rand)):
        for mode in MODES:
            for w in (8, 12, 16):
                cfg = Config(w=w, mode=mode)
                wid = rotator.widths(w, cfg.M)
                pipe = pipeline8.Pipeline8(cfg)
                groups = {1: ["L7", "R1", "R2", "O1"], 2: ["F4", "O2"], 3: ["L2", "Q1", "Q2", "O3"],
                          4: ["DL", "PA", "PB", "PC", "RE", "IM", "OUT"]}
                width = {"PA": wid["rsu"], "PB": wid["rot"]}
                prev, tog = None, {g: 0 for g in groups}
                for x in data:
                    pipe.step(int(x))
                    snap = {name: getattr(pipe.s, name) for g in groups.values() for name in g}
                    if prev is not None:
                        for g, names in groups.items():
                            for nm in names:
                                a, b = snap[nm], prev[nm]
                                a = a if isinstance(a, (list, tuple)) else [a]
                                b = b if isinstance(b, (list, tuple)) else [b]
                                mask = (1 << width.get(nm, w)) - 1
                                tog[g] += sum(bin((u ^ v) & mask).count("1") for u, v in zip(a, b))
                    prev = {k: (list(v) if isinstance(v, (list, tuple)) else v) for k, v in snap.items()}
                clocks = len(data) - 1
                rows.append({"input": src, "mode": mode, "w": w,
                             "per_stage": {str(g): tog[g] / clocks for g in groups},
                             "total": sum(tog.values()) / clocks})
    return {"samples": n_samples, "rows": rows}


def stage_timing() -> list[dict]:
    """Where each stage's frame starts (enabled clocks after x0) and what it waits for."""
    return [
        {"stage": 1, "starts": 0, "output_order": "x'1 x'2 x'3 x'4 x'5 x'6 x'0 x'7", "latency": 3,
         "storage": "L7 (7), R1, R2"},
        {"stage": 2, "starts": 3, "output_order": "x''1 x''2 x''0 x''4 x''5 x''6 x''3 x''7", "latency": 5,
         "storage": "F4 (4)"},
        {"stage": 3, "starts": 8, "output_order": "x'''0 x'''2 x'''1 x'''6 x'''3 x'''5 x'''4 x'''7", "latency": 3,
         "storage": "L2 (2), Q1, Q2"},
        {"stage": 4, "starts": 11, "output_order": "X0 X1 X2 X3 X4 X5 X6 X7", "latency": 8,
         "storage": "DL (9), PA, PB, PC, RE (2), IM (6)"},
    ]
