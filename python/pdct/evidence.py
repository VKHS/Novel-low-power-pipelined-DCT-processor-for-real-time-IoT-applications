"""The numbers behind the results page (artifact/index.html) and docs/results.md.

``collect`` runs every experiment of ``analysis``, the second-route cross-checks and the fault
controls, and states the claims with their basis:

    built    computed here from the bit-accurate and cycle-accurate models and the vectors
    ci       established by a CI job outside Python (Icarus, g++ C simulation, Octave)
    paper    quoted from the paper, not re-measured here
    pending  not measured yet

Freshness: ``meta.source`` is the digest of python/pdct/*.py and vectors/*; a test fails when
the committed evidence.json was built from other sources.
"""
from __future__ import annotations

import hashlib
import json
import math
import platform
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from . import analysis as A
from . import core8, core16, dct2d, emit, flowgraph, pipeline2d, pipeline8, reference, rotator
from .core8 import Config

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = 1

CITATION = {
    "authors": "AbdolVahab Khalili Sadaghiani, Behjat Forouzandeh",
    "title": "Novel low-power pipelined DCT processor for real-time IoT applications",
    "journal": "Journal of Real-Time Image Processing", "volume": 20, "article": 49, "year": 2023,
    "doi": "10.1007/s11554-023-01304-9",
}


# ============================================================================ helpers
def _clean(o, nd: int = 7):
    """JSON-safe copy: NumPy scalars to Python, floats rounded to ``nd`` significant digits,
    non-finite floats to None."""
    if isinstance(o, dict):
        return {str(k): _clean(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v, nd) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        if not math.isfinite(f):
            return None
        return float(f"{f:.{nd}g}")
    return o


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def source_digest(root: Path = ROOT) -> dict:
    """Digest of everything the numbers depend on: model sources and golden vectors."""
    files = sorted((root / "python" / "pdct").glob("*.py")) + sorted(p for p in (root / "vectors").iterdir()
                                                                       if p.is_file())
    h, n = hashlib.sha256(), 0
    for p in files:
        rel = p.relative_to(root).as_posix()
        h.update(f"{rel}:{_sha(p.read_bytes())}\n".encode())
        n += 1
    return {"sha256": h.hexdigest(), "n_files": n}


def environment() -> dict:
    env = {"python": platform.python_version(), "numpy": np.__version__, "platform": platform.system().lower()}
    try:
        import skimage
        env["scikit-image"] = skimage.__version__
    except Exception:                                                  # pragma: no cover
        pass
    return env


# ============================================================================ constants
def constants() -> dict:
    out = {}
    for m in rotator.MODE_NAMES:
        mode = rotator.MODES[m]
        rows = []
        for r in rotator.report(m):
            rot = mode.rotations[r["k"]]
            rows.append({**r, "rsu_terms_list": [list(t) for t in rot.rsu],
                         "rsd_re_list": [list(t) for t in rot.rsd_re], "rsd_im_list": [list(t) for t in rot.rsd_im],
                         "gain_err_im": rot.gain_error("im")})
        out[m] = {"rotations": rows, "ss2": {**rotator.ss2_report(m), "terms_list": [list(t) for t in mode.ss2]},
                  "G": mode.G, "E": mode.E, "S2": mode.S2, "widths_w12": rotator.widths(12, mode),
                  "widths_w16": rotator.widths(16, mode), "sixteen": core16.rotation_report(m)}
    out["fig6_note"] = rotator.paper_rsd_note()
    return out


def ss2_limit() -> dict:
    """1-D SQNR of the paper's constants with the stage-3 constant exact (sqrt(2)/2) and as drawn
    (0.1011_2), the rotations as realised -- isolates what limits the paper mode."""
    rng = np.random.default_rng(7)
    x = rng.integers(-128, 128, (20000, 8)).astype(float)
    ref = reference.dct(x) / np.sqrt(2)
    out = {}
    for name, c in (("0.1011_2", 0.6875), ("exact", 1 / np.sqrt(2))):
        y = flowgraph.dct8_graph(x, ss2=c, mode=rotator.MODES["paper"], exact_rot=False)
        out[name] = A.sqnr_db(ref, y)
    y = flowgraph.dct8_graph(x, ss2=0.6875)
    out["0.1011_2 with exact rotations"] = A.sqnr_db(ref, y)
    return out


# ============================================================================ vectors
def vector_sets(root: Path = ROOT) -> dict:
    vdir = root / "vectors"
    man = json.loads((vdir / "manifest.json").read_text())
    sets = {}
    for name, e in man.items():
        files = {}
        for suf in ("in.txt", "out.txt", "stim.hex", "expect.hex"):
            p = vdir / f"{name}_{suf}"
            if p.exists():
                b = p.read_bytes()
                files[suf] = {"sha256": _sha(b), "bytes": len(b)}
        sets[name] = {**e, "files": files}
    m = (vdir / "manifest.json").read_bytes()
    return {"sets": sets, "manifest": {"sha256": _sha(m), "bytes": len(m)}}


def _load_set(root: Path, name: str):
    vdir = root / "vectors"
    x = np.loadtxt(vdir / f"{name}_in.txt", dtype=np.int64, ndmin=2)
    y = np.loadtxt(vdir / f"{name}_out.txt", dtype=np.int64, ndmin=2)
    return x, y


def _functional(e: dict, x: np.ndarray) -> np.ndarray:
    if e["kind"] == "dct8":
        return core8.dct8_fixed(x, Config(w=e["w"], mode=e["mode"]))
    if e["kind"] == "dct16":
        return core16.dct16_fixed(x, Config(w=e["w"], mode=e["mode"]))
    b = x.reshape(len(x), 8, 8)
    return np.swapaxes(dct2d.dct2d_fixed(b, e["w"], e["mode"], 8), -1, -2).reshape(len(x), 64)


def _cycle(e: dict, x: np.ndarray) -> np.ndarray:
    if e["kind"] == "dct8":
        out, _ = pipeline8.run_frames(x.tolist(), Config(w=e["w"], mode=e["mode"]))
        return np.array(out)
    if e["kind"] == "dct2d8":
        res = pipeline2d.run_blocks(x.reshape(len(x), 8, 8).tolist(), e["w"], e["mode"])
        return np.swapaxes(np.array(res), -1, -2).reshape(len(x), 64)
    return None


# ============================================================================ fault controls
@contextmanager
def _patched(obj, attr, value):
    old = getattr(obj, attr)
    setattr(obj, attr, value)
    try:
        yield
    finally:
        setattr(obj, attr, old)


def _with_rotation(mode: str, k: int, **changes):
    m = rotator.MODES[mode]
    rots = dict(m.rotations)
    rots[k] = rotator.Rotation(**{**rots[k].__dict__, **changes})
    return rotator.Mode(m.name, m.ss2, rots)


def controls(root: Path = ROOT) -> list[dict]:
    """Deliberate faults in the functional and in the cycle model; each must make at least one
    vector set fail (the vectors notice a wrong constant, rounding rule, tap or phase)."""
    man = json.loads((root / "vectors" / "manifest.json").read_text())
    data = {n: _load_set(root, n) for n in man}

    def failing(fn) -> list[str]:
        bad = []
        for n, e in man.items():
            x, y = data[n]
            try:
                got = fn(e, x)
            except Exception:
                got = None
            if got is not None and not np.array_equal(got, y):
                bad.append(n)
        return bad

    out = []

    def run(fault, layer, fn):
        bad = failing(fn)
        out.append({"fault": fault, "layer": layer, "failing": bad, "detected": len(bad) > 0})

    modes = dict(rotator.MODES)

    def with_modes(new, odd=None):
        """Run the functional models with other constant sets (8-point units and, through the
        16-point units built from them, the 16-point processor)."""
        m16 = {m: {"A": rotator.Mode(core16.MODES16[m]["A"].name, new[m].ss2,
                                     (odd or {}).get(m, core16.MODES16[m]["A"].rotations)), "B": new[m]}
               for m in new}

        def fn(e, x):
            with _patched(rotator, "MODES", new), _patched(core8, "MODES", new), _patched(core16, "MODES16", m16):
                return _functional(e, x)
        return fn

    run("x\u20334 and x\u20337 scaled by 0.1010\u2082 instead of 0.1011\u2082", "constants",
        with_modes({**modes, "paper": rotator.Mode("paper", ((1, 1), (3, 1)), modes["paper"].rotations)}))
    run("COR.2 Gaussian integer 50 + j20 instead of 50 + j21", "constants",
        with_modes({**modes, "paper": _with_rotation("paper", 2, b=20)}))
    run("RSD-2 without its last term", "constants",
        with_modes({**modes, "paper": _with_rotation("paper", 2, rsd_re=((5, -1), (12, 1)), rsd_im=((5, -1), (12, 1)))}))
    run("RSD-1 without the negation of X7", "constants",
        with_modes({**modes, "paper": _with_rotation("paper", 1, rsd_im=((3, 1), (5, 1)))}))
    odd = {}
    for m in rotator.MODE_NAMES:
        rots = dict(core16.MODES16[m]["A"].rotations)
        o3 = rots["O3"]
        rots["O3"] = rotator.Rotation(**{**o3.__dict__, "rsd_im": tuple((sh, -g) for sh, g in o3.rsd_im)})
        odd[m] = rots
    run("16-point O3 without the negation of its imaginary part", "constants", with_modes(modes, odd))

    def trunc_ss(e, x):
        with _patched(core8, "rno", lambda z, s: z >> s):
            return _functional(e, x)
    run("safe scaling \u00f72 truncates instead of OR-ing the dropped bit into the LSB", "rounding", trunc_ss)

    def half_up(e, x):
        from . import rotator as R
        with _patched(R, "rne", lambda z, s: (z + (1 << (s - 1))) >> s):
            return _functional(e, x)
    run("rotation outputs rounded half up instead of half to even", "rounding", half_up)

    def cyc(table, value):
        def fn(e, x):
            if e["kind"] == "dct16":
                return None
            with _patched(pipeline8, table, value):
                return _cycle(e, x)
        return fn
    s4 = list(pipeline8.S4_OUT)
    s4[7] = "DL8"
    run("stage 4 takes X0 from tap 9 instead of tap 7", "cycle model", cyc("S4_OUT", tuple(s4)))
    s4 = list(pipeline8.S4_OUT)
    s4[5] = "RE1"
    run("stage 4 takes X6 from the real line", "cycle model", cyc("S4_OUT", tuple(s4)))
    run("stage 4 starts COR.1 on tap 1 instead of tap 4", "cycle model",
        cyc("S4_START", {4: (2, 0), 5: (1, 0), 7: (3, 0)}))
    s3 = list(pipeline8.S3_OUT)
    s3[0], s3[1] = s3[1], s3[0]
    run("stage 3 sends x\u20347 before x\u20344", "cycle model", cyc("S3_OUT", tuple(s3)))
    s1 = list(pipeline8.S1_OUT)
    s1[0] = "R1"
    run("stage 1 sends x\u20327 in the slot of x\u20320 (register R1 instead of R2)", "cycle model", cyc("S1_OUT", tuple(s1)))
    return out


# ============================================================================ cross-checks
def cross_checks(root: Path = ROOT) -> list[dict]:
    out = []

    def add(cid, text, ok, detail):
        out.append({"id": cid, "check": text, "ok": bool(ok), "detail": detail})

    rng = np.random.default_rng(3)
    x = rng.standard_normal((300, 8)) * 100
    n = np.arange(8)
    direct = np.array([[sum(v[i] * math.cos((2 * i + 1) * k * math.pi / 16) for i in range(8))
                        * (math.sqrt(0.125) if k == 0 else 0.5) for k in range(8)] for v in x])
    e1 = float(np.abs(direct - reference.dct(x)).max())
    add("reference", "the reference DCT equals Eq. (1) of the paper evaluated term by term", e1 < 1e-9, f"max difference {e1:.1e}")
    e2 = float(np.abs(flowgraph.dct8_graph(x) - reference.dct(x) / math.sqrt(2)).max())
    add("graph", "the flow graph with exact constants is the DCT divided by \u221a2", e2 < 1e-9, f"max difference {e2:.1e}")
    man = json.loads((root / "vectors" / "manifest.json").read_text())
    for name, e in man.items():
        xin, yout = _load_set(root, name)
        f_ok = np.array_equal(_functional(e, xin), yout)
        c = _cycle(e, xin)
        c_ok = c is None or np.array_equal(c, yout)
        add(f"vec:{name}", f"{name}: bit-accurate model{' and cycle model' if c is not None else ''} reproduce the committed outputs",
            f_ok and c_ok, f"{len(xin)} frames")
    add("emit", "generated RTL, HLS and MATLAB constant files equal a fresh run", emit.stale(root) == [],
        ", ".join(emit.stale(root)) or "4 files")
    return out


# ============================================================================ claims
def _pc(x: float, nd: int) -> str:
    """Signed percentage with a typographic minus."""
    return f"{x * 100:+.{nd}f} %".replace("-", "\u2212")


def _row(rows, **kw):
    return next(r for r in rows if all(r.get(k) == v for k, v in kw.items()))


def claims(d: dict) -> list[dict]:
    acc = d["accuracy_1d"]["rows"]
    s = lambda n, m, w: _row(acc, n=n, mode=m, w=w)["sqnr"]
    ovf = d["overflow"]["rows"]
    ph = d["photos"]["rows"]
    lad = d["ladder"]["rows"]
    comp = d["compression"]["rows"]
    tog = d["implementation"]["toggles"]["rows"]
    note = {r["k"]: r for r in d["constants"]["fig6_note"]}
    cpaper = {r["k"]: r for r in d["constants"]["paper"]["rotations"]}

    def mean(rows, key):
        v = [r[key] for r in rows]
        return sum(v) / len(v)

    ssim8 = [mean([r for r in ph if r["n"] == 8 and r["mode"] == "paper" and r["w"] == w], "ssim") for w in A.WS_IMG]
    ssim16 = [mean([r for r in ph if r["n"] == 16 and r["mode"] == "paper" and r["w"] == w], "ssim") for w in A.WS_IMG]
    n_img = len(d["photos"]["images"])
    sizes = sorted({tuple(i["shape"]) for i in d["photos"]["images"]}, key=lambda t: t[0] * t[1])
    hd = _row(lad, source="retina", size="1080p", n=8, w=12)
    f8 = A.PAPER["table3"]["Proposed"][5]
    gap = max(abs(r["psnr_hw"] - r["psnr_float"]) for r in comp)
    t12 = [r for r in tog if r["w"] == 12 and r["mode"] == "paper"]
    tphoto = _row(t12, input="photo rows (camera)")
    trand = _row(t12, input="uniform random")
    st4 = tphoto["per_stage"]["4"] / tphoto["total"]
    vec = d["vectors"]["sets"]
    stream_sets = [n for n, e in vec.items() if e["kind"] in ("dct8", "dct2d8")]
    plateau = next(w for w in A.WS if s(8, "paper", 16) - s(8, "paper", w) < 0.1)
    rot = lambda m, key: max(abs(r[key]) for r in d["constants"][m]["rotations"])     # noqa: E731
    fine_ang, fine_gain = rot("fine", "angle_err_rad"), rot("fine", "gain_err")
    paper_ang, paper_gain = rot("paper", "angle_err_rad"), rot("paper", "gain_err")
    ctrl = d["controls"]
    return [
        {"id": "C1", "basis": "built",
         "claim": "The 8-point pipeline takes one sample per clock in natural order and returns X0 ... X7 in natural order, "
                  f"{pipeline8.LATENCY} enabled clocks after x0, frame after frame.",
         "evidence": f"cycle model = bit-accurate model on every 8-point vector set ({sum(1 for n in vec if n.startswith('p8'))} sets, "
                     "with and without paused input); register plan of 40 W-bit words plus the rotation unit's PA and PB",
         "reproduce": "pytest python/tests/test_pipeline8.py"},
        {"id": "C2", "basis": "built",
         "claim": "No word between the stages leaves its W bits, for W = 8 ... 16, both constant sets, 8 and 16 points; "
                  "the tightest node reaches the limit exactly.",
         "evidence": f"{len(ovf)} configurations, {sum(r['failures'] for r in ovf)} failures on near-corner and random inputs; "
                     f"largest fill {max(r['max_fill'] for r in ovf):.3f}. The 16-point stage-5 sums before the \u221a2/2 "
                     f"scaling need one more bit (fill up to {max(r['stage5_internal_fill'] or 0 for r in ovf):.3f}).",
         "reproduce": "pytest python/tests/test_core8.py -k range"},
        {"id": "C3", "basis": "built",
         "claim": f"With the constants of the paper the 1-D SQNR is {s(8, 'paper', 8):.1f} dB at W = 8 and levels off at "
                  f"{s(8, 'paper', 16):.1f} dB from W = {plateau} on; the 0.1011\u2082 scaling of x\u20334 and x\u20337 sets that level "
                  f"({d['ss2_limit']['exact']:.1f} dB with \u221a2/2 exact).",
         "evidence": "accuracy_1d: 20 000 random 8-bit frames against the double-precision DCT",
         "reproduce": "python3 -m pdct info"},
        {"id": "C4", "basis": "built",
         "claim": f"The same datapath with finer constants reaches {s(8, 'fine', 16):.1f} dB (8-point) and "
                  f"{s(16, 'fine', 16):.1f} dB (16-point) at W = 16.",
         "evidence": f"accuracy_1d, mode fine: angle errors up to {fine_ang:.1e} rad, gain errors up to {fine_gain:.1e} "
                     "(paper's constants: up to "
                     f"{paper_ang:.1e} rad and {paper_gain:.1e})",
         "reproduce": "python3 -m pdct info"},
        {"id": "C5", "basis": "built",
         "claim": "RSD-2 and RSD-3 as drawn in Fig. 6 cannot give the gains the flow graph needs "
                  f"({_pc(note[2]['relative_error'], 0)} and {_pc(note[3]['relative_error'], 0)} at the best binary point); "
                  f"RSD-1 can ({_pc(note[1]['relative_error'], 2)}). Here RSD-2 and RSD-3 give "
                  f"{_pc(cpaper[2]['gain_err'], 3)} and {_pc(cpaper[3]['gain_err'], 3)}.",
         "evidence": "constants.fig6_note: U\u2096\u00b7|a\u2096 + jb\u2096|\u00b7D\u2096 for the drawn shift sets, binary point placed where it comes closest",
         "reproduce": "pytest python/tests/test_rotator.py -k fig6"},
        {"id": "C6", "basis": "built",
         "claim": "The 16-point processor keeps all seven rotations in two shared units, four in stage 4 and three in stage 5, "
                  "with the Gaussian integers of Table 2.",
         "evidence": f"core16: SQNR {s(16, 'paper', 16):.1f} dB (paper constants) and {s(16, 'fine', 24):.1f} dB (fine, W = 24)",
         "reproduce": "pytest python/tests -k sixteen"},
        {"id": "C7", "basis": "built",
         "claim": f"On {n_img} photographs from {sizes[0][1]} \u00d7 {sizes[0][0]} to {sizes[-1][1]} \u00d7 {sizes[-1][0]} pixels the 8 \u00d7 8 "
                  "processor with the paper's constants gives a mean SSIM of "
                  + ", ".join(f"{v:.4f}" for v in ssim8) + " at W = 8, 10, 12, 14, 16 (16 \u00d7 16: "
                  + ", ".join(f"{v:.4f}" for v in ssim16) + ").",
         "evidence": "photos: reconstruction by a double-precision inverse DCT, rounded to 8 bits; Tables 6 and 7 of the "
                     "paper (BSD-100) are quoted beside it on the page",
         "reproduce": "python3 scripts/make_artifact.py"},
        {"id": "C8", "basis": "built",
         "claim": f"The 8 \u00d7 8 2-D processor returns its first coefficient {pipeline2d.LATENCY_2D} clocks after the first pixel and "
                  f"then one coefficient per clock: a 1080p frame takes {hd['clocks_per_frame']:,} clocks, "
                  f"{hd['clocks_per_frame'] / f8 / 1e3:.2f} ms at the {f8} MHz of Table 3.",
         "evidence": "pipeline2d cycle model = bit-accurate model on the 2-D vector sets; clock frequency quoted from the paper",
         "reproduce": "pytest python/tests/test_dct2d.py"},
        {"id": "C9", "basis": "built",
         "claim": f"Zonal compression (64:k and 256:k, k = 1, 3, 6, 10) from the processor's coefficients at W = "
                  f"{d['compression']['w']} reconstructs within {gap:.3f} dB of double precision.",
         "evidence": "compression: four photographs",
         "reproduce": "python3 scripts/make_artifact.py"},
        {"id": "C10", "basis": "built",
         "claim": f"Register switching activity of the 8-point pipeline at W = 12: {tphoto['total']:.0f} bit toggles per clock on "
                  f"photograph rows, {trand['total']:.0f} on random samples; stage 4 accounts for {st4 * 100:.0f} %.",
         "evidence": "toggle_activity: cycle model, every register, Hamming distance between consecutive clocks",
         "reproduce": "python3 scripts/make_artifact.py"},
        {"id": "C11", "basis": "built",
         "claim": f"Each of {len(ctrl)} deliberate faults (constants, rounding rules, delay-line taps, output order) makes at least "
                  "one vector set fail.",
         "evidence": "; ".join(f"{c['fault']}: {len(c['failing'])} sets" for c in ctrl),
         "reproduce": "python3 scripts/make_artifact.py"},
        {"id": "C12", "basis": "ci",
         "claim": f"The RTL reproduces every streamed vector set ({len(stream_sets)} sets: 8-point and 8 \u00d7 8 2-D, paused input "
                  "included) word for word, with the first output on the expected clock.",
         "evidence": "CI job rtl: Icarus Verilog test benches sim/tb_pdct8_core.v, sim/tb_pdct8_2d.v; Verilator lint",
         "reproduce": "python3 scripts/run_rtl.py"},
        {"id": "C13", "basis": "ci",
         "claim": f"The HLS kernels (8-point and 2-D cycle-exact, 16-point per frame) and the MATLAB model reproduce all "
                  f"{len(vec)} vector sets.",
         "evidence": "CI jobs hls-csim (g++ with the stand-in and the official ap_int headers) and octave",
         "reproduce": "python3 scripts/run_hls_csim.py; octave --eval \"addpath('matlab'); run_tests\""},
        {"id": "C14", "basis": "paper",
         "claim": "Artix-7 XC7A25T, WL = 8, Vivado 2019.1: 8-point 352 LUT, 440 FF, no DSP, 256 MHz, 80 mW, latency 51 clocks; "
                  "16-point 468 LUT, 621 FF, 198 MHz, 112 mW, latency 89 clocks.",
         "evidence": "Tables 3 and 4 of the paper", "reproduce": "-"},
        {"id": "C15", "basis": "pending",
         "claim": "LUT, FF, clock frequency and power of this repository's RTL on the same device.",
         "evidence": "not synthesised here; scripts/vivado_synth.tcl and artifact/data/fpga_measured.template.json",
         "reproduce": "vivado -mode batch -source scripts/vivado_synth.tcl"},
    ]


# ============================================================================ collect
def collect(root: Path = ROOT, log=lambda s: None) -> dict:
    d: dict = {"schema": SCHEMA}
    d["meta"] = {"citation": CITATION,
                 "repository": "https://github.com/VKHS/Novel-low-power-pipelined-DCT-processor-for-real-time-IoT-applications",
                 "source": source_digest(root), "environment": environment(),
                 "commands": {"rebuild": "python3 scripts/make_artifact.py", "verify": "python3 scripts/make_artifact.py --check",
                              "node": "node artifact/tests/selfcheck.js artifact/index.html"}}
    d["paper"] = A.PAPER
    log("constants")
    d["constants"] = constants()
    d["ss2_limit"] = ss2_limit()
    log("vectors")
    d["vectors"] = vector_sets(root)
    log("accuracy 1-D")
    d["accuracy_1d"] = A.accuracy_1d()
    log("range")
    d["overflow"] = A.overflow_scan()
    log("photographs")
    d["photos"] = A.photos()
    log("compression")
    d["compression"] = A.compression()
    log("resolution ladder")
    d["ladder"] = A.resolution_ladder()
    log("implementation")
    d["implementation"] = {"latency": pipeline8.LATENCY, "latency_2d": pipeline2d.LATENCY_2D,
                           "stages": A.stage_timing(),
                           "registers": {f"{m}_w{w}": A.register_inventory(w, m) for m in rotator.MODE_NAMES for w in (8, 12, 16)},
                           "adders": {m: A.adder_inventory(m) for m in rotator.MODE_NAMES},
                           "toggles": A.toggle_activity()}
    log("controls")
    d["controls"] = controls(root)
    log("cross-checks")
    d["cross_checks"] = cross_checks(root)
    d = _clean(d)
    d["claims"] = claims(d)
    return d


def to_json(d: dict) -> str:
    return json.dumps(d, indent=1, ensure_ascii=True) + "\n"


if __name__ == "__main__":                                             # pragma: no cover
    sys.stdout.write(to_json(collect(log=lambda s: print(s, file=sys.stderr))))
