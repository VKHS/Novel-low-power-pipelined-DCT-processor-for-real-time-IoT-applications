"""The modified Loeffler signal flow graph of the 8-point processor (Fig. 3 of the paper), with
the pairing, the signs and the scaling that this implementation uses.

Stage 1 (pairs of the in-order input stream)          x'0 = x0 + x7    x'7 = x0 - x7
                                                       x'1 = x1 + x2    x'2 = x1 - x2
                                                       x'3 = x3 + x4    x'4 = x3 - x4
                                                       x'5 = x5 + x6    x'6 = x5 - x6
Stage 2 (safe scaling /2, then butterflies)            x''1 = x'1 + x'5   x''5 = x'1 - x'5
                                                       x''2 = x'2 + x'6   x''6 = x'2 - x'6
                                                       x''0 = x'3 + x'0   x''3 = x'3 - x'0
                                                       x''4 = x'4         x''7 = x'7
Stage 3 (safe scaling /2; x''4 and x''7 x sqrt(2)/2)   x'''0 = x''1 + x''0   x'''1 = x''0 - x''1
                                                       x'''2 = x''2 + x''4   x'''4 = x''4 - x''2
                                                       x'''5 = x''5 + x''7   x'''7 = x''7 - x''5
                                                       x'''3 = x''3          x'''6 = x''6
Stage 4 (unified rotation unit)                        X0 = x'''0, X4 = x'''1
    COR.1  -pi/16, gain 1     on (x'''5 + j x'''2)  ->  X1 = Re,  X7 = -Im
    COR.2   pi/8,  gain sqrt2 on (x'''3 + j x'''6)  ->  X2 = -Re, X6 = -Im
    COR.3  3pi/16, gain 1     on (x'''7 + j x'''4)  ->  X3 = Re,  X5 = Im

The outputs are the orthonormal DCT divided by sqrt(2).  Every butterfly subtracts the later
operand of the input stream from the earlier one (stages 1 and 2) or the earlier from the later
one (stage 3), which is what one adder/subtractor pair with a fixed wiring does.  The signs that
remain are taken by the radius scale-down constants (NEG on X7, negative D for COR.2).

Why it works: stages 1-2 produce Loeffler's even part b0 = a0 + a3, b1 = a1 + a2, -b3, b2 and,
for the odd part (a4..a7 = x3-x4, x2-x5, x1-x6, x0-x7), v = a6 + a5 and u = a6 - a5.  With
alpha = a4 + u/sqrt2, beta = a7 + v/sqrt2, alpha' = a4 - u/sqrt2, beta' = a7 - v/sqrt2:
    X1 = c1 beta + s1 alpha,  X7 = s1 beta - c1 alpha   (rotation by -pi/16)
    X3 = c3 beta' - s3 alpha', X5 = s3 beta' + c3 alpha' (rotation by 3 pi/16)
(c1 = cos pi/16, s1 = sin pi/16, c3 = cos 3pi/16, s3 = sin 3pi/16), so the odd-part rotations of
Loeffler's graph move behind the butterflies at the price of the sqrt(2) on x''4 and x''7.
"""
from __future__ import annotations

import numpy as np

from .rotator import MODES, Mode, rotate_float, value

SQRT2 = np.sqrt(2.0)

#: (stage, kind, outputs, inputs) -- the graph drawn by the figure scripts
GRAPH8 = [
    (1, "bf", ("x'0", "x'7"), ("x0", "x7")),
    (1, "bf", ("x'1", "x'2"), ("x1", "x2")),
    (1, "bf", ("x'3", "x'4"), ("x3", "x4")),
    (1, "bf", ("x'5", "x'6"), ("x5", "x6")),
    (2, "bf", ("x''1", "x''5"), ("x'1", "x'5")),
    (2, "bf", ("x''2", "x''6"), ("x'2", "x'6")),
    (2, "bf", ("x''0", "x''3"), ("x'3", "x'0")),
    (2, "pass", ("x''4",), ("x'4",)),
    (2, "pass", ("x''7",), ("x'7",)),
    (3, "bf", ("x'''0", "x'''1"), ("x''1", "x''0")),
    (3, "bf", ("x'''2", "x'''4"), ("x''2", "x''4")),
    (3, "bf", ("x'''5", "x'''7"), ("x''5", "x''7")),
    (3, "pass", ("x'''3",), ("x''3",)),
    (3, "pass", ("x'''6",), ("x''6",)),
    (4, "rot", ("X1", "X7"), ("x'''5", "x'''2")),
    (4, "rot", ("X2", "X6"), ("x'''3", "x'''6")),
    (4, "rot", ("X3", "X5"), ("x'''7", "x'''4")),
    (4, "pass", ("X0",), ("x'''0",)),
    (4, "pass", ("X4",), ("x'''1",)),
]


def stages_float(x, ss2: float = 1 / SQRT2, mode: Mode | None = None, exact_rot: bool = True):
    """Evaluate the graph in floating point; returns the node values of every stage.

    ``ss2`` is the stage-3 constant (sqrt(2)/2 ideally); with ``exact_rot`` the rotations are
    the ideal ones, otherwise the realised constants of ``mode`` (U |z| D and angle of z).
    """
    x = np.asarray(x, dtype=float)
    x0, x1, x2, x3, x4, x5, x6, x7 = (x[..., i] for i in range(8))
    p = {0: x0 + x7, 7: x0 - x7, 1: x1 + x2, 2: x1 - x2, 3: x3 + x4, 4: x3 - x4, 5: x5 + x6, 6: x5 - x6}
    q = {i: v / 2 for i, v in p.items()}
    s = {1: q[1] + q[5], 5: q[1] - q[5], 2: q[2] + q[6], 6: q[2] - q[6],
         0: q[3] + q[0], 3: q[3] - q[0], 4: q[4], 7: q[7]}
    r = {i: v / 2 for i, v in s.items()}
    r[4] = s[4] * ss2
    r[7] = s[7] * ss2
    t = {0: r[1] + r[0], 1: r[0] - r[1], 2: r[2] + r[4], 4: r[4] - r[2],
         5: r[5] + r[7], 7: r[7] - r[5], 3: r[3], 6: r[6]}
    X = np.zeros(x.shape, dtype=float)
    X[..., 0], X[..., 4] = t[0], t[1]
    mode = mode or MODES["paper"]
    for rot in mode.rotations.values():
        re, im = (t[i] for i in rot.inputs)
        if exact_rot:
            a, b = rotate_float(re, im, rot)
        else:
            z = (re + 1j * im) * complex(rot.a, rot.b) * value(rot.rsu)
            a, b = z.real * value(rot.rsd_re), z.imag * value(rot.rsd_im)
        X[..., rot.outputs[0]], X[..., rot.outputs[1]] = a, b
    return {"x'": p, "x''": s, "x'''": t, "X": X}


def dct8_graph(x, **kw) -> np.ndarray:
    """Output of the flow graph (= orthonormal DCT / sqrt 2 when every constant is exact)."""
    return stages_float(x, **kw)["X"]
