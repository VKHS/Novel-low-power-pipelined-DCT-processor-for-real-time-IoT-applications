"""The unified micro-rotation unit of stage 4 (COR.1, COR.2, COR.3) and the stage-3 sqrt(2) scaling.

Each rotation of the modified Loeffler flow graph is realised as in Figs. 5 and 6 of the paper:

    radius scale-up  RSU_k : P = U_k p,  Q = U_k q              (shift-add, right shifts)
    rotation         Z_k   : R + jI = (P + jQ)(a_k + j b_k)       (Gaussian integer, shift-add)
    radius scale-down RSD_k: X_re = D_re,k R,  X_im = D_im,k I     (shift-add, sign included)

so that U_k |a_k + j b_k| D_k equals the gain g_k that the flow graph needs (1, sqrt 2, 1)
and the angle of a_k + j b_k approximates the rotation angle (-pi/16, pi/8, 3 pi/16).

Two constant sets are provided:

``"paper"``  Table 1 Gaussian integers 10 - j2, 50 + j21, 50 + j33; RSU-1..3 with the shift
             sets of Fig. 6 (U = 0.625, 0.84375, 0.46875); RSD-1 of Fig. 6 (2^-3 + 2^-5, with
             NEG on X7); RSD-2 and RSD-3 chosen so that the gains are sqrt 2 and 1 (see
             ``paper_rsd_note``); stage-3 scaling 0.1011_2 = 11/16 (Section 2).
``"fine"``   the same datapath with finer constants (angle errors below 4e-5 rad, gain errors
             below 2e-5, six-term sqrt(2)/2): an accuracy reference for long word lengths.

Arithmetic is exact up to the final rounding: the RSU keeps ``G`` guard bits, the RSD ``E``
extra bits, and each output is rounded once, half to even, back to the word length.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np

from .fixedpoint import rne, rno

Terms = Tuple[Tuple[int, int], ...]          # ((shift, sign), ...): value = sum sign * 2^-shift

SQRT2 = math.sqrt(2.0)


def value(terms: Terms) -> float:
    """Real value of a signed power-of-two term list."""
    return float(sum(s * 2.0 ** -sh for sh, s in terms))


def apply_terms(z, terms: Terms, scale: int):
    """Exact ``z * value(terms) * 2^scale`` (every shift must be <= scale)."""
    acc = 0
    for sh, s in terms:
        if sh > scale:
            raise ValueError("term shift exceeds the guard bits")
        t = z << (scale - sh)
        acc = acc + t if s > 0 else acc - t
    return acc


def csd(v: int) -> Terms:
    """Canonical signed-digit form of an integer as ((bit, sign), ...), LSB first."""
    out, i, v = [], 0, int(v)
    neg = v < 0
    v = abs(v)
    while v:
        if v & 1:
            d = 2 - (v & 3)
            out.append((i, -d if neg else d))
            v -= d
        v >>= 1
        i += 1
    return tuple(out)


@dataclass(frozen=True)
class Rotation:
    k: int                    # COR.k
    angle: float              # target rotation angle (rad)
    gain: float               # gain the flow graph needs
    a: int                    # Gaussian integer a + j b
    b: int
    rsu: Terms                # U_k
    rsd_re: Terms             # D for the real output (its sign is the output sign)
    rsd_im: Terms             # D for the imaginary output
    inputs: Tuple[int, int]   # stage-3 nodes x'''(re), x'''(im)
    outputs: Tuple[int, int]  # DCT outputs X(re), X(im)

    @property
    def name(self) -> str:
        return f"COR.{self.k}"

    @property
    def radius(self) -> float:
        return math.hypot(self.a, self.b)

    @property
    def realised_angle(self) -> float:
        return math.atan2(self.b, self.a)

    @property
    def angle_error(self) -> float:
        return self.realised_angle - self.angle

    def realised_gain(self, part: str = "re") -> float:
        d = self.rsd_re if part == "re" else self.rsd_im
        return value(self.rsu) * self.radius * value(d)

    def gain_error(self, part: str = "re") -> float:
        return abs(self.realised_gain(part)) / self.gain - 1.0


@dataclass(frozen=True)
class Mode:
    name: str
    ss2: Terms                     # stage-3 scaling of x''(4), x''(7) (target sqrt(2)/2)
    rotations: Dict[int, Rotation]

    @property
    def G(self) -> int:            # guard bits after the RSU
        return max(sh for r in self.rotations.values() for sh, _ in r.rsu)

    @property
    def E(self) -> int:            # extra bits after the RSD
        return max(sh for r in self.rotations.values() for sh, _ in r.rsd_re + r.rsd_im)

    @property
    def S2(self) -> int:           # fraction bits of the stage-3 scaling product
        return max(sh for sh, _ in self.ss2)


_IN = {1: (5, 2), 2: (3, 6), 3: (7, 4)}
_OUT = {1: (1, 7), 2: (2, 6), 3: (3, 5)}
_ANG = {1: -math.pi / 16, 2: math.pi / 8, 3: 3 * math.pi / 16}
_GAIN = {1: 1.0, 2: SQRT2, 3: 1.0}


def _neg(t: Terms) -> Terms:
    return tuple((sh, -s) for sh, s in t)


def _rot(k, a, b, rsu, rsd_re, rsd_im) -> Rotation:
    return Rotation(k, _ANG[k], _GAIN[k], a, b, rsu, rsd_re, rsd_im, _IN[k], _OUT[k])


_D2_PAPER = ((5, -1), (12, 1), (13, 1))     # -(2^-5 - 2^-12 - 2^-13): gain sqrt2, both outputs negated
_D2_FINE = ((0, -1), (2, -1), (9, 1), (15, -1))

MODES: Dict[str, Mode] = {
    "paper": Mode("paper", ((1, 1), (3, 1), (4, 1)), {
        1: _rot(1, 10, -2, ((1, 1), (3, 1)), ((3, 1), (5, 1)), ((3, -1), (5, -1))),
        2: _rot(2, 50, 21, ((1, 1), (2, 1), (4, 1), (5, 1)), _D2_PAPER, _D2_PAPER),
        3: _rot(3, 50, 33, ((2, 1), (3, 1), (4, 1), (5, 1)), ((5, 1), (8, 1), (11, 1)),
                ((5, 1), (8, 1), (11, 1))),
    }),
    "fine": Mode("fine", ((0, 1), (2, -1), (4, -1), (6, 1), (8, 1), (14, 1)), {
        1: _rot(1, 191, -38, ((7, 1),), ((1, 1), (3, 1), (5, 1), (10, 1), (14, 1)),
                _neg(((1, 1), (3, 1), (5, 1), (10, 1), (14, 1)))),
        2: _rot(2, 268, 111, ((8, 1),), _D2_FINE, _D2_FINE),
        3: _rot(3, 431, 288, ((9, 1),), ((0, 1), (6, -1), (8, 1), (11, -1), (14, -1)),
                ((0, 1), (6, -1), (8, 1), (11, -1), (14, -1))),
    }),
}

MODE_NAMES = tuple(MODES)

#: Fig. 6 of the paper, as drawn: RSU-k with right shifts and RSD-k with left shifts.
PAPER_FIG6 = {
    1: {"rsu": (3, 1), "rsd": (3, 1), "neg": True},
    2: {"rsu": (5, 4, 2, 1), "rsd": (5, 2, 1), "neg": False},
    3: {"rsu": (5, 4, 3, 2), "rsd": (5, 4, 3, 2), "neg": False},
}


def paper_rsd_note() -> list[dict]:
    """Gain of each rotation if the RSD of Fig. 6 is read as an integer with its binary point
    placed anywhere: U |z| D_fig6 2^-s for the best s, against the gain the flow graph needs."""
    out = []
    for k, f in PAPER_FIG6.items():
        r = MODES["paper"].rotations[k]
        u = sum(2.0 ** -s for s in f["rsu"])
        d = sum(2 ** s for s in f["rsd"])
        prod = u * r.radius * d
        s = round(math.log2(prod / r.gain))
        out.append({"k": k, "rsu_fig6": list(f["rsu"]), "rsd_fig6": list(f["rsd"]), "neg_fig6": f["neg"],
                    "U": u, "D_fig6": d, "product": prod, "best_shift": s,
                    "gain_at_best_shift": prod / 2 ** s, "needed": r.gain,
                    "relative_error": prod / 2 ** s / r.gain - 1.0})
    return out


def ss2_apply(v, mode: Mode):
    """Stage-3 scaling of x''(4) and x''(7): exact product, von Neumann rounding."""
    return rno(apply_terms(v, mode.ss2, mode.S2), mode.S2)


def rsu(p, rot: Rotation, mode: Mode):
    """Radius scale-up: P = U_k p with G guard bits (exact)."""
    return apply_terms(p, rot.rsu, mode.G)


def gauss(P, Q, rot: Rotation):
    """Rotation by the Gaussian integer a + j b (exact)."""
    return rot.a * P - rot.b * Q, rot.b * P + rot.a * Q


def rsd(R, I, rot: Rotation, mode: Mode):
    """Radius scale-down with the output signs, then one round-half-even back to W bits."""
    s = mode.G + mode.E
    return (rne(apply_terms(R, rot.rsd_re, mode.E), s),
            rne(apply_terms(I, rot.rsd_im, mode.E), s))


def rotate(p, q, rot: Rotation, mode: Mode):
    """Complete COR.k on (re, im) = (p, q): RSU -> rotation -> RSD -> rounding."""
    P, Q = rsu(p, rot, mode), rsu(q, rot, mode)
    R, I = gauss(P, Q, rot)
    return rsd(R, I, rot, mode)


def _abs_sum(terms: Terms, scale: int) -> int:
    return sum(1 << (scale - sh) for sh, _ in terms)


def widths(w: int, mode: Mode) -> dict:
    """Word lengths inside the unit for W-bit inputs (sign included)."""
    m = 1 << (w - 1)
    p = max(m * _abs_sum(r.rsu, mode.G) for r in mode.rotations.values())
    rr = max(m * _abs_sum(r.rsu, mode.G) * (abs(r.a) + abs(r.b)) for r in mode.rotations.values())
    y = max(m * _abs_sum(r.rsu, mode.G) * (abs(r.a) + abs(r.b)) *
            max(_abs_sum(r.rsd_re, mode.E), _abs_sum(r.rsd_im, mode.E))
            for r in mode.rotations.values())
    return {"rsu": p.bit_length() + 1, "rot": rr.bit_length() + 1, "rsd": y.bit_length() + 1}


def report(mode_name: str) -> list[dict]:
    """Angle and gain errors and shift-add size of every rotation of a mode."""
    mode = MODES[mode_name]
    rows = []
    for k, r in mode.rotations.items():
        rows.append({
            "k": k, "name": r.name, "angle_deg": math.degrees(r.angle), "a": r.a, "b": r.b,
            "realised_deg": math.degrees(r.realised_angle), "angle_err_rad": r.angle_error,
            "radius": r.radius, "U": value(r.rsu), "D_re": value(r.rsd_re), "D_im": value(r.rsd_im),
            "gain_needed": r.gain, "gain": abs(r.realised_gain("re")), "gain_err": r.gain_error("re"),
            "rsu_terms": len(r.rsu), "rot_terms": len(csd(r.a)) + len(csd(r.b)),
            "rsd_terms": len(r.rsd_re), "inputs": r.inputs, "outputs": r.outputs,
        })
    return rows


def ss2_report(mode_name: str) -> dict:
    mode = MODES[mode_name]
    v = value(mode.ss2)
    return {"value": v, "target": 1 / SQRT2, "relative_error": v * SQRT2 - 1.0, "terms": len(mode.ss2)}


def rotate_float(p, q, rot: Rotation):
    """The ideal rotation the unit approximates: g_k e^{j angle} (p + j q) with the output signs."""
    z = (np.asarray(p, float) + 1j * np.asarray(q, float)) * rot.gain * np.exp(1j * rot.angle)
    sre = 1.0 if value(rot.rsd_re) > 0 else -1.0
    sim = 1.0 if value(rot.rsd_im) > 0 else -1.0
    return sre * z.real, sim * z.imag
