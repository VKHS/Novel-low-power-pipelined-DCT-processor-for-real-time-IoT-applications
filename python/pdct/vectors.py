"""Golden test vectors shared by the RTL test benches, the HLS C simulation and MATLAB.

For every set ``<name>`` in ``vectors/``:

``<name>_in.txt``     one input frame per line (8 or 16 samples, or 64 samples of an 8 x 8 block
                      in raster order), signed decimal
``<name>_out.txt``    the processor's output for that frame, signed decimal (2-D: column order)
``<name>_stim.hex``   streaming sets only: one line per clock, {in_valid, in_data} (9 bits) --
                      frames, clocks with in_valid = 0 (paused input) and flush clocks
``<name>_expect.hex`` streaming sets only: every valid output word in order, W-bit hex

``manifest.json`` lists the parameters of every set and, for the streaming sets, the clock at
which the first valid output appears.  Inputs: all-extreme frames (every sample -128 or +127,
and alternating), impulses, rows and blocks of a photograph, and uniform random data.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import core16, dct2d
from .core8 import Config, dct8_fixed
from .fixedpoint import to_hex
from .pipeline2d import Pipeline2D
from .pipeline8 import LATENCY, Pipeline8

ROOT = Path(__file__).resolve().parents[2]
VEC = ROOT / "vectors"

SETS = {
    "p8_paper_w8":   {"kind": "dct8", "mode": "paper", "w": 8},
    "p8_paper_w10":  {"kind": "dct8", "mode": "paper", "w": 10},
    "p8_paper_w12":  {"kind": "dct8", "mode": "paper", "w": 12},
    "p8_paper_w16":  {"kind": "dct8", "mode": "paper", "w": 16},
    "p8_fine_w12":   {"kind": "dct8", "mode": "fine", "w": 12},
    "p8_fine_w16":   {"kind": "dct8", "mode": "fine", "w": 16},
    "d2_paper_w12":  {"kind": "dct2d8", "mode": "paper", "w": 12},
    "d2_fine_w16":   {"kind": "dct2d8", "mode": "fine", "w": 16},
    "p16_paper_w12": {"kind": "dct16", "mode": "paper", "w": 12},
    "p16_fine_w16":  {"kind": "dct16", "mode": "fine", "w": 16},
}
MODE_ID = {"paper": 0, "fine": 1}


def _photo() -> np.ndarray:
    """A real image for the vectors (scikit-image 'camera', 512 x 512, 8-bit)."""
    from skimage import data
    return data.camera().astype(np.int64)


def frames_1d(n: int, seed: int, photo: np.ndarray | None) -> np.ndarray:
    rng = np.random.default_rng(seed)
    f = [np.full(n, -128), np.full(n, 127), np.tile([127, -128], n // 2), np.tile([-128, 127], n // 2),
         np.tile([127, 127, -128, -128], n // 4)]
    for k in range(n):
        e = np.zeros(n, dtype=np.int64)
        e[k] = 127 if k % 2 == 0 else -128
        f.append(e)
    if photo is not None:
        rows = photo[rng.integers(0, photo.shape[0], 24)]
        for r, c in zip(rows, rng.integers(0, photo.shape[1] - n, 24)):
            f.append(r[c:c + n] - 128)
    f += list(rng.integers(-128, 128, (64 - len(f) % 64 + 32, n)))
    return np.array(f, dtype=np.int64)


def blocks_2d(seed: int, photo: np.ndarray | None) -> np.ndarray:
    rng = np.random.default_rng(seed)
    b = [np.full((8, 8), -128), np.full((8, 8), 127), np.indices((8, 8)).sum(0) % 2 * 255 - 128]
    if photo is not None:
        for r, c in zip(rng.integers(0, 64, 5), rng.integers(0, 64, 5)):
            b.append(photo[8 * r:8 * r + 8, 8 * c:8 * c + 8] - 128)
    b += list(rng.integers(-128, 128, (4, 8, 8)))
    return np.array(b, dtype=np.int64)


def gap_pattern(n_words: int, seed: int) -> list[bool]:
    """Per clock: True = in_valid.  About 8 % single-clock pauses and three longer pauses."""
    rng = np.random.default_rng(seed + 1000)
    en = []
    long_at = set(rng.integers(0, n_words, 3).tolist())
    for i in range(n_words):
        if i in long_at:
            en += [False] * int(rng.integers(5, 21))
        if rng.random() < 0.08:
            en.append(False)
        en.append(True)
    return en


def stream(model, words: list[int], seed: int, latency: int):
    """Run a cycle model over ``words`` with pauses; returns (stimulus, outputs, first clock)."""
    en_pat = gap_pattern(len(words) + latency, seed)
    flush = [0] * latency
    data = words + flush
    stim, outs, first, i = [], [], None, 0
    rng = np.random.default_rng(seed + 7)
    for clk, en in enumerate(en_pat):
        x = data[i] if en else int(rng.integers(-128, 128))
        y, valid = model.step(x, en)
        stim.append((int(en), x))
        if valid:
            first = clk if first is None else first
            outs.append(y)
        if en:
            i += 1
        if i == len(data):
            break
    return stim, outs, first


def build(name: str, spec: dict, photo: np.ndarray | None, out: Path = VEC) -> dict:
    w, mode, kind = spec["w"], spec["mode"], spec["kind"]
    seed = sum(map(ord, name))
    man = {"kind": kind, "mode": mode, "mode_id": MODE_ID[mode], "w": w}
    if kind == "dct8":
        cfg = Config(w=w, mode=mode)
        x = frames_1d(8, seed, photo)
        y = dct8_fixed(x, cfg)
        stim, outs, first = stream(Pipeline8(cfg), [int(v) for v in x.ravel()], seed, LATENCY)
        assert outs[:y.size] == [int(v) for v in y.ravel()], name
        man.update({"n": 8, "b_in": 8, "f_in": 0, "F": cfg.F, "latency": LATENCY})
    elif kind == "dct2d8":
        x = blocks_2d(seed, photo)
        y = np.swapaxes(dct2d.dct2d_fixed(x, w, mode, 8), -1, -2)       # column order
        from .pipeline2d import LATENCY_2D
        stim, outs, first = stream(Pipeline2D(w, mode), [int(v) for v in x.ravel()], seed, LATENCY_2D)
        assert outs[:y.size] == [int(v) for v in y.ravel()], name
        x = x.reshape(len(x), 64)
        y = y.reshape(len(y), 64)
        man.update({"n": 64, "F": dct2d.col_cfg(w, mode).F, "latency": LATENCY_2D})
    else:
        cfg = Config(w=w, mode=mode)
        x = frames_1d(16, seed, photo)
        y = core16.dct16_fixed(x, cfg)
        stim = outs = first = None
        man.update({"n": 16, "b_in": 8, "f_in": 0, "F": cfg.F})
    files = {"in": "\n".join(" ".join(str(int(v)) for v in r) for r in x) + "\n",
             "out": "\n".join(" ".join(str(int(v)) for v in r) for r in y) + "\n"}
    man["frames"] = int(len(x))
    if stim is not None:
        files["stim"] = "".join(format((e << 8) | (v & 0xFF), "03x") + "\n" for e, v in stim)
        files["expect"] = "".join(to_hex(v, w) + "\n" for v in outs[:y.size])
        man.update({"clocks": len(stim), "outputs": int(y.size), "first_out_clock": first})
    for key, text in files.items():
        ext = "hex" if key in ("stim", "expect") else "txt"
        (out / f"{name}_{key}.{ext}").write_text(text)
    return man


def write_all(out: Path = VEC) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    photo = _photo()
    manifest = {name: build(name, spec, photo, out) for name, spec in SETS.items()}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return manifest
