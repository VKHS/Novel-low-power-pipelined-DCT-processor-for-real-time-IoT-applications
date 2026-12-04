"""A NumPy interpreter of the traced ONNX graphs.

``run(model, x, W)`` evaluates a graph node by node (integer mode: the rounding functions with
their exact integer semantics) as a second route next to ONNX Runtime.  ``linear(model, M)``
evaluates it with every rounding replaced by an exact scaling: the result is the linear map
that the processor's constants realise, rounding left out (its "effective" transform).
"""
from __future__ import annotations

import numpy as np

from . import onnx_proto as P

_NP = {P.INT64: np.int64, P.INT32: np.int32, P.DOUBLE: np.float64, 13: np.uint64, P.BOOL: np.bool_}


def _floor_shift(z, s):
    return np.floor_divide(z, 1 << s)


def _round_int(kind, s, z):
    q = _floor_shift(z, s)
    if kind == "shr":
        return q
    if kind == "rnd":
        return _floor_shift(z + (1 << (s - 1)), s)
    r = z - q * (1 << s)
    h = 1 << (s - 1)
    if kind == "rne":
        return q + ((r > h) | ((r == h) & (q % 2 == 1))).astype(np.int64)
    if s == 1:
        return q | r
    return np.where(r > h, q + 1, np.where(r == h, q | 1, q))


def _attrs(n):
    out = {}
    for a in n.attribute:
        if a.type == P.A_INT:
            out[a.name] = a.i
        elif a.type == P.A_INTS:
            out[a.name] = list(a.ints)
        elif a.type == P.A_STRING:
            out[a.name] = a.s.decode()
        elif a.type == P.A_TENSOR:
            out[a.name] = P.tensor_value(a.t)
        elif a.type == P.A_FLOAT:
            out[a.name] = a.f
    return out


def evaluate(model, feeds: dict, linear: bool = False) -> dict:
    env = {t.name: P.tensor_value(t) for t in model.graph.initializer}
    env.update(feeds)
    for n in model.graph.node:
        a = _attrs(n)
        x = [env[i] for i in n.input]
        op = n.op_type
        if n.domain == "pdct":
            kind = op.rstrip("0123456789")
            s = int(op[len(kind):])
            y = x[0] / float(1 << s) if linear else _round_int(kind, s, x[0])
        elif op == "Cast":
            to = a["to"]
            y = x[0].astype(np.float64) if linear and to in (P.INT64, P.INT32) else x[0].astype(_NP[to])
        elif op == "Gather":
            y = np.take(x[0], int(x[1]), axis=a.get("axis", 0))
        elif op == "Unsqueeze":
            y = np.expand_dims(x[0], tuple(int(v) for v in np.atleast_1d(x[1])))
        elif op == "Concat":
            y = np.concatenate(x, axis=a["axis"])
        elif op == "Transpose":
            y = np.transpose(x[0], a["perm"])
        elif op in ("Add", "Sub", "Mul", "Max", "Less", "Pow"):
            f = {"Add": np.add, "Sub": np.subtract, "Mul": np.multiply, "Max": np.maximum, "Less": np.less,
                 "Pow": np.power}[op]
            y = f(x[0], x[1])
        elif op == "Neg":
            y = -x[0]
        elif op == "BitShift":
            y = (x[0] << x[1]) if a["direction"] == "LEFT" else (x[0] >> x[1])
        elif op == "Where":
            y = np.where(x[0], x[1], x[2])
        elif op == "Identity":
            y = x[0]
        elif op in ("BitwiseAnd", "BitwiseOr"):
            y = (x[0] & x[1]) if op == "BitwiseAnd" else (x[0] | x[1])
        elif op == "MatMul":
            y = x[0] @ x[1]
        else:
            raise NotImplementedError(op)
        env[n.output[0]] = y
    return {o.name: env[o.name] for o in model.graph.output}


def run(model, x, W: int):
    out = evaluate(model, {"x": np.asarray(x, dtype=np.int32), "W": np.array(W, dtype=np.int64)})
    return out["X"], out["X_dct"]


def linear(model, M: int) -> np.ndarray:
    """Effective transform matrix A (X = A x, orthonormal scale) with exact scalings in place of
    every rounding; W = 24 only sets the alignment, which the output scale undoes."""
    out = evaluate(model, {"x": np.eye(M, dtype=np.float64), "W": np.array(24, dtype=np.int64)}, linear=True)
    return out["X_dct"].T
