"""Bit-accurate ONNX graphs of the processors, traced from the Python models themselves.

The models of ``python/pdct`` are written on columns of integers (one column per word of the
flow graph) with ``+``, ``-``, constant shifts and products, and the rounding primitives of
``pdct.fixedpoint``.  Tracing runs exactly that code on symbolic columns (:class:`Sym`): every
operation appends an ONNX node instead of computing, so the graph is the model's own arithmetic,
operation for operation, and cannot drift from it.

* Integers are ``int64`` tensors; every word of the processor fits (the largest intermediate,
  inside a scale-down block, is below 2^50).
* An arithmetic right shift by s is ``(z - (z & (2^s - 1))) / 2^s`` (exact division), so it
  rounds towards minus infinity on negative words like the hardware.
* The rounding primitives are ONNX local functions of the domain ``pdct`` (one node each in the
  graph): ``rno1`` (von Neumann rounding, ``(z >> 1) | z[0]``), ``rno<s>`` (round half to odd),
  ``rne<s>`` (round half to even), ``rnd<s>`` (round half up, the dropped bit as carry-in).
* Every node is named after its place in the architecture (``dct128/dct4_64/A64/micro/...``).
* The word length W is a graph input of its own: it sets only the input alignment and the
  output scale, since the arithmetic after the alignment is the same for every W and no word
  overflows.
"""
from __future__ import annotations

import contextlib
import importlib
import itertools
import math
import pkgutil
import sys
from collections import Counter, defaultdict

import numpy as np

from . import onnx_proto as P

OPSET = 18
DOMAIN = "pdct"


# ============================================================================ symbolic values
class Sym:
    """An int64 tensor of the traced graph: one word of the flow graph for every frame."""
    __slots__ = ("b", "n", "shape")
    __array_priority__ = 10_000

    def __init__(self, b: "Builder", name: str, shape: tuple):
        self.b, self.n, self.shape = b, name, tuple(shape)

    @property
    def rank(self) -> int:
        return len(self.shape)

    # arithmetic --------------------------------------------------------------------------
    def __add__(self, o):
        return self.b.binary("Add", self, o)

    def __radd__(self, o):
        return self.b.binary("Add", o, self)

    def __sub__(self, o):
        return self.b.binary("Sub", self, o)

    def __rsub__(self, o):
        return self.b.binary("Sub", o, self)

    def __neg__(self):
        return self.b.unary("Neg", self)

    def __mul__(self, o):
        return self.b.binary("Mul", self, o)

    def __rmul__(self, o):
        return self.b.binary("Mul", o, self)

    def __lshift__(self, k):
        k = int(k)
        return self if k == 0 else self.b.binary("Mul", self, 1 << k, label=f"shl{k}")

    def __rshift__(self, k):
        k = int(k)
        return self if k == 0 else self.b.call(f"shr{k}", self)

    def __and__(self, o):
        return self.b.binary("BitwiseAnd", self, o)

    def __or__(self, o):
        return self.b.binary("BitwiseOr", self, o)

    # anything that would need the value at trace time is an error ------------------------
    def __bool__(self):
        raise TypeError("data-dependent branch in a traced model")

    def __int__(self):
        raise TypeError("data-dependent integer in a traced model")

    __index__ = __int__

    def __array__(self, *a, **k):
        raise TypeError("numpy conversion of a traced value")


class SymArray:
    """A traced (..., M) array: the last axis holds the words of a frame.  Built from columns
    (``np.stack``) it keeps them, so taking a column back costs no node; the packed tensor is
    emitted only when something needs it whole (a transpose, the graph output)."""

    def __init__(self, b: "Builder", name, shape: tuple, cols=None):
        self.b, self._n, self.shape, self.cols = b, name, tuple(shape), cols
        self.home, self._words = list(b.scopes), {}          # words are taken where the array was made

    @property
    def n(self) -> str:
        if self._n is None:
            rank = self.cols[0].rank
            ax = self.b.const_vec([rank])
            parts = [self.b.emit("Unsqueeze", [c.n, ax], label="unsqueeze") for c in self.cols]
            self._n = self.b.emit("Concat", parts, label=f"pack{len(parts)}", axis=rank)
        return self._n

    @property
    def ndim(self):
        return len(self.shape)

    def __getitem__(self, key):
        if not (isinstance(key, tuple) and len(key) == 2 and key[0] is Ellipsis):
            raise TypeError(f"unsupported index {key!r}")
        i = int(key[1]) % self.shape[-1]
        if self.cols is not None:
            return self.cols[i]
        if i not in self._words:
            here, self.b.scopes = self.b.scopes, list(self.home)
            try:
                out = self.b.emit("Gather", [self.n, self.b.const(i)], label=f"word{i}", axis=self.ndim - 1)
            finally:
                self.b.scopes = here
            self._words[i] = Sym(self.b, out, self.shape[:-1])
        return self._words[i]

    def astype(self, *a, **k):
        return self


class NpShim:
    """numpy for the traced modules: ``asarray``, ``stack`` and ``swapaxes`` accept traced values."""

    def __init__(self, real):
        self._np = real

    def __getattr__(self, k):
        return getattr(self._np, k)

    def asarray(self, x, dtype=None, **k):
        if isinstance(x, (Sym, SymArray)):
            return x
        return self._np.asarray(x, dtype=dtype, **k)

    def stack(self, seq, axis=0):
        seq = list(seq)
        if not any(isinstance(c, Sym) for c in seq):
            return self._np.stack(seq, axis=axis)
        b = next(c.b for c in seq if isinstance(c, Sym))
        cols = [c if isinstance(c, Sym) else b.lift(c) for c in seq]
        rank = cols[0].rank
        if axis not in (-1, rank):
            raise TypeError("only stacking along the last axis is traced")
        return SymArray(b, None, cols[0].shape + (len(cols),), cols=cols)

    def swapaxes(self, a, i, j):
        if not isinstance(a, SymArray):
            return self._np.swapaxes(a, i, j)
        r = a.ndim
        perm = list(range(r))
        i, j = i % r, j % r
        perm[i], perm[j] = perm[j], perm[i]
        out = a.b.emit("Transpose", [a.n], label="transpose", perm=perm)
        shape = list(a.shape)
        shape[i], shape[j] = shape[j], shape[i]
        return SymArray(a.b, out, tuple(shape))


# ============================================================================ rounding functions
ROUND_DOC = {
    "shr": "arithmetic right shift by {s} bits (floor): (z - (z & (2^{s} - 1))) / 2^{s}",
    "rnd": "round half up by {s} bits: floor((z + 2^{s1}) / 2^{s}); hardware: (z >>> {s}) + z[{s1}], the dropped MSB as "
           "the carry-in",
    "rne": "round half to even by {s} bits (convergent rounding); hardware: (z >>> {s}) + (z[{s1}] & (z[{s}] | "
           "z[{s2}:0] != 0))",
    "rne1": "round half to even by 1 bit (convergent rounding); hardware: (z >>> 1) + (z[0] & z[1])",
    "rno": "round half to odd by {s} bits: q = z >>> {s}, r = z[{s1}:0]; q + 1 if r > 2^{s1}, q | 1 if r = 2^{s1}, "
           "else q",
    "rno1": "von Neumann rounding (jamming) by 1 bit: (z >>> 1) | z[0], the dropped bit OR-ed into the LSB, no adder",
}


def _function(kind: str, s: int):
    nodes = []
    k = itertools.count()

    def n(op, ins, **attrs):
        out = f"t{next(k)}"
        nodes.append(P.node(op, ins, [out], **attrs))
        return out

    def c(v):
        return n("Constant", [], value=np.array(v, dtype=np.int64))

    if kind == "rnd":
        z = n("Add", ["z", c(1 << (s - 1))])
    else:
        z = "z"
    r = n("BitwiseAnd", [z, c((1 << s) - 1)])
    q = n("Div", [n("Sub", [z, r]), c(1 << s)])
    if kind in ("shr", "rnd"):
        y = q
    elif kind == "rno" and s == 1:
        y = n("BitwiseOr", [q, r])
    else:
        h = c(1 << (s - 1))
        one = c(1)
        gt, eq = n("Greater", [r, h]), n("Equal", [r, h])
        if kind == "rne":
            odd = n("Equal", [n("BitwiseAnd", [q, one]), one])
            inc = n("Cast", [n("Or", [gt, n("And", [eq, odd])])], to=P.INT64)
            y = n("Add", [q, inc])
        else:
            y = n("Where", [gt, n("Add", [q, one]), n("Where", [eq, n("BitwiseOr", [q, one]), q])])
    nodes.append(P.node("Identity", [y], ["y"]))
    doc = ROUND_DOC.get(f"{kind}{s}", ROUND_DOC[kind]) if s == 1 else ROUND_DOC[kind]
    f = P.MSG["FunctionProto"](name=f"{kind}{s}", domain=DOMAIN, doc_string=doc.format(s=s, s1=s - 1, s2=max(s - 2, 0)))
    f.input.append("z")
    f.output.append("y")
    f.node.extend(nodes)
    f.opset_import.append(P.opset("", OPSET))
    return f


# ============================================================================ graph builder
class Builder:
    def __init__(self):
        self.nodes, self.inits, self.consts = [], [], {}
        self.functions = {}
        self.scopes: list[str] = []
        self.k = 0
        self.ops = defaultdict(Counter)        # scope -> operation counts
        self.W = None
        self.align_cache = {}

    # names ---------------------------------------------------------------------------------
    def fresh(self) -> str:
        self.k += 1
        return f"v{self.k}"

    @property
    def scope(self) -> str:
        return "/".join(self.scopes) or "input"

    @contextlib.contextmanager
    def push(self, name: str):
        parts = name.split("/")
        if self.scopes and parts[0] == self.scopes[-1]:      # dct16 inside dct16, COR.O1/rsu inside COR.O1
            parts = parts[1:]
        self.scopes.extend(parts)
        try:
            yield
        finally:
            del self.scopes[len(self.scopes) - len(parts):]

    # constants -----------------------------------------------------------------------------
    def const(self, v, dtype=np.int64) -> str:
        key = (np.dtype(dtype).str, float(v) if np.dtype(dtype).kind == "f" else int(v))
        if key not in self.consts:
            if np.dtype(dtype).kind == "f":
                name = f"cf_{len(self.consts)}"
            else:
                name = f"c_{'m' if v < 0 else ''}{abs(int(v))}"
            self.inits.append(P.tensor(name, np.array(v, dtype=dtype)))
            self.consts[key] = name
        return self.consts[key]

    def const_vec(self, v) -> str:
        key = ("vec", tuple(int(x) for x in v))
        if key not in self.consts:
            name = "axes_" + "_".join(str(x).replace("-", "m") for x in v)
            self.inits.append(P.tensor(name, np.array(v, dtype=np.int64)))
            self.consts[key] = name
        return self.consts[key]

    def lift(self, v) -> Sym:
        raise TypeError("a constant word in a traced output")

    # nodes ---------------------------------------------------------------------------------
    def emit(self, op, inputs, domain="", label=None, **attrs) -> str:
        out = self.fresh()
        self.nodes.append(P.node(op, inputs, [out], name=f"{self.scope}/{label or op}_{self.k}", domain=domain, **attrs))
        return out

    def _operand(self, a):
        return a.n if isinstance(a, Sym) else self.const(int(a))

    def binary(self, op, a, b, label=None) -> Sym:
        sa, sb = isinstance(a, Sym), isinstance(b, Sym)
        if op == "Add" and not sb and int(b) == 0:
            return a
        if op == "Add" and not sa and int(a) == 0:
            return b
        if op == "Sub" and not sb and int(b) == 0:
            return a
        if op == "Sub" and not sa and int(a) == 0:
            return self.unary("Neg", b)
        if op == "Mul":
            c = b if sa else a
            s = a if sa else b
            if not (sa and sb):
                c = int(c)
                if c == 1:
                    return s
                if c == -1:
                    return self.unary("Neg", s)
                label = label or ("mul" if c & (c - 1) else f"shl{c.bit_length() - 1}")
        shape = max((x.shape for x in (a, b) if isinstance(x, Sym)), key=len)
        kind = {"Add": "add", "Sub": "sub", "Mul": label or "mul", "BitwiseAnd": "and", "BitwiseOr": "or"}[op]
        self.ops[self.scope][kind] += 1
        return Sym(self, self.emit(op, [self._operand(a), self._operand(b)], label=label), shape)

    def unary(self, op, a) -> Sym:
        self.ops[self.scope][op.lower()] += 1
        return Sym(self, self.emit(op, [a.n]), a.shape)

    def call(self, fname: str, a: Sym) -> Sym:
        kind = fname.rstrip("0123456789")
        s = int(fname[len(kind):])
        if fname not in self.functions:
            self.functions[fname] = _function(kind, s)
        self.ops[self.scope][fname] += 1
        return Sym(self, self.emit(fname, [a.n], domain=DOMAIN, label=fname), a.shape)

    # input alignment with W as a graph input -------------------------------------------------
    def align_runtime(self, x: Sym) -> Sym:
        if "a" not in self.align_cache:
            with self.push("align"):
                a = self.emit("Sub", [self.W, self.const(9)], label="F")              # F = W - 9
                up = self.emit("Max", [a, self.const(0)], label="left_shift")
                u64 = self.emit("Cast", [self.const(1)], label="one_u64", to=13)
                sh = self.emit("Cast", [up], label="shift_u64", to=13)
                p2 = self.emit("Cast", [self.emit("BitShift", [u64, sh], label="pow2", direction="LEFT")], label="pow2_i64",
                               to=P.INT64)
                neg = self.emit("Less", [a, self.const(0)], label="W_below_9")
                self.align_cache.update(a=a, p2=p2, neg=neg)
        c = self.align_cache
        with self.push("align"):
            self.ops[self.scope]["align"] += 1
            upv = self.emit("Mul", [x.n, c["p2"]], label="x_shifted")
            dn = self.call("rno1", x)
            return Sym(self, self.emit("Where", [c["neg"], dn.n, upv], label="aligned"), x.shape)


# ============================================================================ patching the models
_ORIG = {}


def _pdct_modules():
    import pdct
    mods = [pdct]
    for m in pkgutil.iter_modules(pdct.__path__):
        if m.name in ("__main__",):
            continue
        mods.append(importlib.import_module(f"pdct.{m.name}"))
    return mods


@contextlib.contextmanager
def tracing(b: Builder):
    """Run the pdct models on symbolic values: rounding primitives, numpy entry points, the
    input alignment and the scopes of the architecture are redirected to the builder."""
    from pdct import fixedpoint as fp
    import pdct.core8 as core8
    mods = _pdct_modules()
    orig_prims = {name: getattr(fp, name) for name in ("rnd", "rne", "rno", "shift_round")}

    def prim(name):
        orig = orig_prims[name]

        def f(z, s):
            if not isinstance(z, Sym):
                return orig(z, s)
            if name == "shift_round":
                return f_rne(z, s) if s >= 1 else z << (-s)
            if s == 0:
                return z
            return b.call(f"{name}{s}", z)
        return f
    f_rne = prim("rne")
    repl = {orig_prims[n]: (prim(n) if n != "rne" else f_rne) for n in orig_prims}
    orig_align = core8.align_input
    f_rno = repl[orig_prims["rno"]]

    def align(x, cfg):
        if not isinstance(x, (Sym, SymArray)):
            return orig_align(x, cfg)
        if cfg.f_in == 0:                      # the samples entering the processor: depends on W
            return b.align_runtime(x)
        a = cfg.align                          # inside (2-D column pass, the 16-point part): same for every W
        with b.push("align"):
            return x << a if a >= 0 else f_rno(x, -a)
    repl[orig_align] = align

    def scoped(fn, namer):
        def w(*a, **k):
            with b.push(namer(*a, **k)):
                return fn(*a, **k)
        w.__wrapped__ = fn
        return w

    scopes = {}
    try:
        import pdct.core16 as core16
        scopes[core16.dct16_fixed] = lambda *a, **k: "dct16"
        scopes[core16._ss2] = lambda *a, **k: "ss2"
    except ImportError:
        pass
    import pdct.rotator as rot
    scopes.update({core8.dct8_fixed: lambda *a, **k: "dct8",
                   core8.stage1: lambda *a, **k: "stage1", core8.stage2: lambda *a, **k: "stage2",
                   core8.stage3: lambda *a, **k: "stage3", core8.stage4: lambda *a, **k: "stage4",
                   rot.rotate: lambda p, q, r, m: r.name, rot.rsu: lambda p, r, m: f"{r.name}/rsu",
                   rot.gauss: lambda P_, Q_, r: f"{r.name}/rotation", rot.rsd: lambda R, I, r, m: f"{r.name}/rsd",
                   rot.ss2_apply: lambda v, m: "ss2"})
    try:
        import pdct.scalable as sc
        import pdct.dct4 as d4
        import pdct.trot as tr
        scopes.update({sc.dct_internal: lambda v, M, cfg, trace=None: f"dct{M}",
                       d4.dct4_fixed: lambda d, N, mode, trace=None: f"dct4_{N}",
                       d4.stage_a: lambda *a, **k: "stageA", d4.fft_dif: lambda *a, **k: "fft",
                       d4.p4_apply: lambda x, y, kind, t: f"W8_{kind}",
                       tr.apply_entry: lambda x, y, e, unit, tag=None: unit.name,
                       tr.micro: lambda *a, **k: "micro"})
    except ImportError:
        pass
    for fn, namer in scopes.items():
        repl[fn] = scoped(repl.get(fn, fn), namer)
    shim = NpShim(np)
    saved = []
    for m in mods:
        for name, val in list(vars(m).items()):
            try:
                hit = val in repl
            except TypeError:
                hit = False
            if hit:
                saved.append((m, name, val))
                setattr(m, name, repl[val])
        if getattr(m, "np", None) is np:
            saved.append((m, "np", np))
            m.np = shim
    try:
        yield
    finally:
        for m, name, val in reversed(saved):
            setattr(m, name, val)


# ============================================================================ models
def build(kind: str, M: int, mode: str, *, two_d: bool = False):
    """Trace one processor.  kind is a label; returns (ModelProto, Builder)."""
    from pdct.core8 import Config
    b = Builder()
    shape = ("frames", M, M) if two_d else ("frames", M)
    b.W = "W"                                  # a graph input of its own (no initializer): every run states W
    x64 = b.emit("Cast", ["x"], label="input_int64", to=P.INT64)
    xs = SymArray(b, x64, (None,) + shape[1:])
    with tracing(b):
        if two_d:
            import pdct.dct2d as d2
            calls = itertools.count()
            core = d2.CORES[M]

            def named(x, cfg):
                with b.push("rows" if next(calls) == 0 else "columns"):
                    return core(x, cfg)
            saved = d2.CORES[M]
            d2.CORES[M] = named
            try:
                out = d2.dct2d_fixed(xs, 12, mode, M)
            finally:
                d2.CORES[M] = saved
        else:
            cfg = Config(w=12, mode=mode)
            if M == 8:
                import pdct.core8 as c8
                out = c8.dct8_fixed(xs, cfg)
            elif M == 16:
                import pdct.core16 as c16
                out = c16.dct16_fixed(xs, cfg)
            else:
                import pdct.scalable as sc
                out = sc.dct_fixed(xs, M, cfg)
    if not isinstance(out, SymArray):
        raise TypeError("the traced model did not return a traced array")
    with b.push("output"):
        X = b.emit("Cast", [out.n], label="words_int32", to=P.INT32)
        off = b.const(10 if two_d else 9)          # F = W - 9 (1-D), W - 10 (2-D: the column pass has 9 integer bits)
        e = b.emit("Cast", [b.emit("Sub", [off, "W"], label="minus_F")], label="minus_F_double", to=P.DOUBLE)
        p2 = b.emit("Pow", [b.const(2.0, np.float64), e], label="two_pow_minus_F")
        g = (M / 4.0) if two_d else math.sqrt(M / 4.0)
        scale = b.emit("Mul", [p2, b.const(g, np.float64)], label="scale")
        Xd = b.emit("Mul", [b.emit("Cast", [out.n], label="words_double", to=P.DOUBLE), scale], label="orthonormal")
    b.nodes.append(P.node("Identity", [X], ["X"], name="output/X"))
    b.nodes.append(P.node("Identity", [Xd], ["X_dct"], name="output/X_dct"))
    g = P.MSG["GraphProto"](name=kind)
    g.node.extend(b.nodes)
    g.initializer.extend(b.inits)
    in_doc = ("signed 8-bit samples (-128 ... 127) as int32; " +
              ("blocks of M x M, rows in raster order" if two_d else "frames of M samples in natural order"))
    g.input.append(P.value_info("x", P.INT32, shape, in_doc))
    g.input.append(P.value_info("W", P.INT64, [], "word length W, 8 ... 24"))
    out_doc = ("processor output words: X[u, v], u vertical, v horizontal frequency" if two_d
               else "processor output words X0 ... X(M-1), natural order")
    g.output.append(P.value_info("X", P.INT32, shape, out_doc + "; two's complement with F = "
                                 + ("W - 10" if two_d else "W - 9") + " fraction bits"))
    g.output.append(P.value_info("X_dct", P.DOUBLE, shape, "the same scaled to the orthonormal DCT"))
    return g, b


def model(graph, b: Builder, doc: str, meta: dict, version: int = 1):
    m = P.ModelProto(ir_version=8, producer_name="pdct.modelfiles", producer_version="1.0",
                     domain="se.liu.pdct", model_version=version, doc_string=doc)
    m.graph.CopyFrom(graph)
    m.opset_import.append(P.opset("", OPSET))
    m.opset_import.append(P.opset(DOMAIN, 1))
    for name in sorted(b.functions):
        m.functions.append(b.functions[name])
    for k, v in meta.items():
        m.metadata_props.add(key=k, value=str(v))
    return m


def reference(M: int, two_d: bool = False, doc: str = "", meta: dict | None = None):
    """Double-precision orthonormal DCT-II (the reference of every accuracy figure)."""
    n = np.arange(M)
    C = np.sqrt(2.0 / M) * np.cos(np.pi * (2 * n[None, :] + 1) * n[:, None] / (2 * M))
    C[0] /= np.sqrt(2.0)
    g = P.MSG["GraphProto"](name=f"dct{'2d' if two_d else ''}{M}_reference")
    g.initializer.append(P.tensor("C_T", C.T.copy()))
    shape = ("frames", M, M) if two_d else ("frames", M)
    g.input.append(P.value_info("x", P.DOUBLE, shape, "samples"))
    g.output.append(P.value_info("X", P.DOUBLE, shape, "orthonormal DCT-II" + (" X[u, v]" if two_d else "")))
    if two_d:
        g.initializer.append(P.tensor("C", C))
        g.node.append(P.node("MatMul", ["x", "C_T"], ["rows"], name="rows"))           # x C^T: rows transformed
        g.node.append(P.node("MatMul", ["C", "rows"], ["X"], name="columns"))         # C (x C^T)
    else:
        g.node.append(P.node("MatMul", ["x", "C_T"], ["X"], name="dct"))
    m = P.ModelProto(ir_version=8, producer_name="pdct.modelfiles", producer_version="1.0",
                     domain="se.liu.pdct", model_version=1, doc_string=doc)
    m.graph.CopyFrom(g)
    m.opset_import.append(P.opset("", OPSET))
    for k, v in (meta or {}).items():
        m.metadata_props.add(key=k, value=str(v))
    return m
