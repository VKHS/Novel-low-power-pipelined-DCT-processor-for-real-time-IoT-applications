"""The folded rotation unit of the compact architecture: one real output per clock.

Fig. 5 of the paper computes both outputs of a rotation at once (RSU, rotation, RSD on a real
and an imaginary path) and is busy in three clocks out of eight.  The compact architecture
computes the *same words* one after the other: an 8-point frame needs six rotation outputs and
two pass-through words (X0, X4), so one chain of shift-add stages that delivers one real output
per clock is busy in every clock and needs neither the second path nor the output delay lines.

Everything before the single final rounding is exact in both units.  An output of COR.k is

    y = round_half_even( (c_A A + c_B B) / 2^point ),      A, B: two stage-3 words

with integers c_A, c_B that contain U_k (radius scale-up), a_k + j b_k and D_k (radius
scale-down).  Any shift-add chain with the same rational coefficients therefore gives the same
output for every input and every word length.  ``prove`` checks exactly that, with rational
arithmetic, for all six outputs and both constant sets.

The chains below use one adder row for the three rotations.  Adder j computes

    v_j = v_(j-1) + g 2^s v_u          v_0 = A;  u = A, B or an earlier v

where (u, s, g) depends on k; v_(j-1) goes straight into the carry chain and the addend is a
multiplexer, so an adder bit takes one 6-input LUT.  The paper's constants need seven adders:

    COR.1   v2 = A + 5 B,  v6 = 5 v2,  y = 5 v6 = 25 (A + 5 B)                          / 2^7
    COR.2   v1 = A + B/2,  v3 = v1 - 2 B - 512 v1,  v5 = v3 + 16 B - 64 A
            = -(575 A + 483/2 B),  y = 9 (1 + 1/32) v5                                  / 2^12
    COR.3   v3 = A + 73/2 B,  v4 = 33 v3,  v6 = v4 - 256 A + 2048 A,  y = (1 - 1/16) v6 / 2^11

The set comes from a computer search over chains of seven adders that share one row: 108 adder
bits at W = 8, and X0 and X4 pass through an addend that adder 6 has anyway (A shifted by 11).
docs/implementation.md, section 11, describes the architecture around it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from typing import Dict, Optional, Tuple

from .fixedpoint import rne
from .rotator import MODES, value

A, B = -1, -2                              # chain sources: the two operands (v_i: i >= 0)
Op = Optional[Tuple[int, int, int]]        # (source, shift, sign); None: the adder adds 0

#: sign of the stage-3 words in the compact pipeline: its stages subtract later - earlier, so
#: every word that is a difference (or a sum of differences) arrives negated
NODE_SIGN = {0: 1, 1: 1, 2: -1, 3: -1, 4: -1, 5: -1, 6: 1, 7: -1}

#: output index -> (k, node A, node B, nb: subtract B, ng: negate the result); k = 0 passes A
SCHEDULE = {0: (0, 0, None, 0, 0), 1: (1, 2, 5, 0, 1), 2: (2, 3, 6, 0, 1), 3: (3, 7, 4, 1, 1),
            4: (0, 1, None, 0, 0), 5: (3, 4, 7, 0, 1), 6: (2, 6, 3, 1, 0), 7: (1, 5, 2, 1, 1)}


@dataclass(frozen=True)
class Chain:
    ops: Dict[int, Tuple[Op, ...]]         # k -> one entry per adder
    point: Dict[int, int]                  # binary point of the last value (rounding position)
    bypass: Tuple[int, int]                # k = 0: adder (1-based) and shift that carry A
    cuts: Dict[int, Tuple[int, ...]]       # PIPE -> adders after which a register follows
    flip: Dict[int, int] = field(default_factory=lambda: {1: 0, 2: 0, 3: 0})   # chain sign vs D_k

    @property
    def n(self) -> int:
        return len(self.ops[1])

    def nodes(self, k: int):
        """Exact coefficients [(c_A, c_B), ...] of v_0 ... v_n for COR.k."""
        v = [(Fraction(1), Fraction(0))]
        src = {A: (Fraction(1), Fraction(0)), B: (Fraction(0), Fraction(1))}
        for op in self.ops[k]:
            cur = v[-1]
            if op is not None:
                u, s, g = op
                w = src[u] if u < 0 else v[u]
                f = Fraction(2) ** s * g
                cur = (cur[0] + f * w[0], cur[1] + f * w[1])
            v.append(cur)
        return v

    def coefficients(self, k: int) -> Tuple[Fraction, Fraction]:
        """(c_A, c_B) of COR.k before rounding, binary point and chain sign included."""
        g = -1 if self.flip[k] else 1
        return tuple(g * c / Fraction(2) ** self.point[k] for c in self.nodes(k)[-1])

    # -------------------------------------------------------------- word lengths
    @property
    def lsb(self):
        """Weight (exponent of 2) of the least significant bit of v_0 ... v_n, shared by the three k."""
        out = [0]
        for j in range(self.n):
            out.append(min([out[j]] + [(0 if op[0] < 0 else out[op[0]]) + op[1]
                                       for op in (self.ops[k][j] for k in (1, 2, 3)) if op is not None]))
        return out

    @property
    def msb(self):
        """Bits above W that v_j needs: |v_j| <= (|c_A| + |c_B|) 2^(W-1)."""
        out = [0]
        for j in range(1, self.n + 1):
            m = max(sum(abs(c) for c in self.nodes(k)[j]) for k in (1, 2, 3))
            b = 0
            while Fraction(2) ** b < m:
                b += 1
            out.append(b)
        return out

    def adder_bits(self, w: int = 8):
        """Length of every carry chain for W-bit operands."""
        lsb, msb = self.lsb, self.msb
        out = []
        for j in range(self.n):
            lo = min((0 if op[0] < 0 else lsb[op[0]]) + op[1] for op in
                     (self.ops[k][j] for k in (1, 2, 3)) if op is not None)
            out.append(w + msb[j + 1] - lo)
        return out


#: one shared adder row per constant set (see the module docstring)
CHAINS: Dict[str, Chain] = {
    "paper": Chain(
        ops={1: ((B, 0, 1), (B, 2, 1), None, None, None, (5, 2, 1), (6, 2, 1)),
             2: ((B, -1, 1), (B, 1, -1), (1, 9, -1), (B, 4, 1), (A, 6, -1), (5, 3, 1), (6, -5, 1)),
             3: ((B, -1, 1), (B, 2, 1), (B, 5, 1), (3, 5, 1), (A, 8, -1), (A, 11, 1), (6, -4, -1))},
        point={1: 7, 2: 12, 3: 11}, bypass=(6, 11),
        cuts={0: (2, 5, 7), 1: (1, 3, 5, 7), 2: (1, 3, 5, 6, 7), 3: (1, 2, 3, 5, 6, 7), 4: (1, 2, 3, 4, 5, 6, 7)}),
    "fine": Chain(      # rotation (three B terms, two A terms, A itself), then the radius scale-down
        ops={1: ((B, 3, 1), (B, 1, -1), (B, -5, -1), (A, -2, 1), (A, -4, -1),
                 (5, -2, 1), (5, -4, 1), (5, -9, 1), (5, -13, 1)),
             2: ((B, -1, 1), (B, -4, -1), (B, -8, -1), (A, -4, 1), (A, -6, -1),
                 (5, -2, 1), None, (5, -9, -1), (5, -15, 1)),
             3: ((B, -1, 1), (B, -4, 1), (A, -9, -1), (A, -5, -1), (A, -3, -1),
                 (5, -6, -1), (5, -8, 1), (5, -11, -1), (5, -14, -1))},
        point={1: 3, 2: 0, 3: 0}, bypass=(4, 0),
        cuts={0: (3, 6, 9), 1: (2, 5, 7, 9), 2: (2, 4, 6, 8, 9), 3: (1, 3, 5, 7, 8, 9), 4: (1, 3, 5, 6, 7, 8, 9)},
        flip={1: 0, 2: 1, 3: 0}),
}


def target(mode: str, out: int) -> Dict[int, Fraction]:
    """Exact coefficients of output ``out`` on the (true-sign) stage-3 nodes, from rotator.MODES."""
    for r in MODES[mode].rotations.values():
        u = Fraction(value(r.rsu))
        (nr, ni), (o_re, o_im) = r.inputs, r.outputs
        if out == o_re:
            d = u * Fraction(value(r.rsd_re))
            return {nr: d * r.a, ni: -d * r.b}
        if out == o_im:
            d = u * Fraction(value(r.rsd_im))
            return {nr: d * r.b, ni: d * r.a}
    return {{0: 0, 4: 1}[out]: Fraction(1)}


def realised(mode: str, out: int) -> Dict[int, Fraction]:
    """The same coefficients as the folded unit realises them under ``SCHEDULE``."""
    k, na, nb_node, nb, ng = SCHEDULE[out]
    g = -1 if ng else 1
    if k == 0:
        return {na: Fraction(g * NODE_SIGN[na])}
    ca, cb = CHAINS[mode].coefficients(k)
    return {na: g * ca * NODE_SIGN[na], nb_node: g * (-cb if nb else cb) * NODE_SIGN[nb_node]}


def prove(mode: str) -> list[dict]:
    """Exactness proof: rational equality of the coefficients of all eight outputs."""
    rows = []
    for out in range(8):
        t, r = target(mode, out), realised(mode, out)
        rows.append({"output": out, "k": SCHEDULE[out][0], "equal": t == r,
                     "coefficients": {n: str(c) for n, c in sorted(t.items())}})
    return rows


def last_level(chain: Chain) -> tuple[dict, int, list[tuple[int, int]]]:
    """How v_n is stored in front of the rounding stage: (rounding position per k, first bit that is
    kept, groups (hi, lo) of up to six lower bits that are stored as one OR each -- the lower bits
    are only needed for the comparison with half an LSB)."""
    n = chain.n
    points = {k: chain.point[k] - chain.lsb[n] for k in (1, 2, 3)}
    points[0] = chain.bypass[1] - chain.lsb[n]
    low = min(points.values()) - 1             # rounding bit of the smallest point
    return points, low, [(min(b + 5, low - 1), b) for b in range(0, low, 6)]


# ============================================================================ control
def level(chain: Chain, pipe: int, adder: int) -> int:
    """Register levels in front of ``adder`` (1-based)."""
    return sum(1 for c in chain.cuts[pipe] if c < adder)


def zero_cut(chain: Chain, pipe: int) -> int:
    """Adder after which the k = 0 path restarts from zero (synchronous reset of that register)."""
    return max(c for c in chain.cuts[pipe] if c < chain.bypass[0])


def sign_spec(mode: str, pipe: int, adder: int):
    """Sign input of an adder for each output X0 ... X7: 0, 1 or None (don't care)."""
    ch = CHAINS[mode]
    ks = (1, 2, 3)
    fixed = {k: (None if ch.ops[k][adder - 1] is None else ch.ops[k][adder - 1]) for k in ks}
    has_b = any(op is not None and op[0] == B for op in fixed.values())
    signs = {op[2] for op in fixed.values() if op is not None}
    if adder == ch.bypass[0]:
        signs.add(1)
    constant = not has_b and len(signs) == 1
    out = []
    for o in range(8):
        k, _, _, nb, _ = SCHEDULE[o]
        if constant:
            out.append(int(signs == {-1}))
        elif k == 0:
            out.append(None if adder <= zero_cut(ch, pipe) else 0)
        elif fixed[k] is None:
            out.append(None if has_b else 0)
        else:
            u, _, g = fixed[k]
            out.append(int(g < 0) ^ (nb if u == B else 0))
    return out, constant


def negate_spec(mode: str):
    """ng for each output X0 ... X7: schedule sign, and the chain sign where it differs from D_k."""
    ch = CHAINS[mode]
    return [SCHEDULE[o][4] ^ (ch.flip[SCHEDULE[o][0]] if SCHEDULE[o][0] else 0) for o in range(8)]


# ============================================================================ register-level model
class FoldedRotator:
    """The unit register for register (``step`` = one enabled clock).

    ``step(a, b, k, signs, ng)`` takes the operands of one output; ``y`` holds the output of the
    operands given ``latency`` clocks earlier.  ``signs[j]`` is the sign input of adder j + 1 and
    ``ng`` the sign of the rounding stage, both for the clock in which that adder is used: the
    control store (``compact8.control_tables``) decodes them for the level the adder sits in.
    """

    def __init__(self, w: int, mode: str = "paper", pipe: int = 0):
        self.w, self.chain = w, CHAINS[mode]
        self.cuts = self.chain.cuts[pipe]
        self.zero = zero_cut(self.chain, pipe)
        self.latency = len(self.cuts) + 1
        self.lsb = self.chain.lsb
        self.lv = [None] * len(self.cuts)      # level i: (k, {source: value}, v)
        self.y = 0

    def _run(self, j0, j1, k, signs, src, v):
        ch, lsb = self.chain, self.lsb
        for j in range(j0, j1):
            if k == 0:
                op = (A, ch.bypass[1], 1) if j + 1 == ch.bypass[0] else None
            else:
                op = ch.ops[k][j]
            l0, l1 = lsb[j], lsb[j + 1]
            v = v << (l0 - l1)
            if op is not None:
                u, s, g = op
                x = src[u] * (1 << ((0 if u < 0 else lsb[u]) + s - l1))
                if u != B and int(g < 0) != signs[j]:
                    raise ValueError(f"control store: sign of adder {j + 1} for k = {k}")
                v = v - x if signs[j] else v + x
            src = {**src, j + 1: v}
        return src, v

    def step(self, a: int, b: int, k: int, signs, ng: int) -> None:
        ch = self.chain
        nxt, inp, j0 = [], (k, {A: a, B: b, 0: a}, a), 0
        for i, c in enumerate(self.cuts):
            if inp is None:
                nxt.append(None)
            else:
                kk, src, v = inp
                src, v = self._run(j0, c, kk, signs, src, v)
                if kk == 0 and c == self.zero:
                    v = 0
                    src = {**src, c: 0}
                nxt.append((kk, src, v))
            inp, j0 = self.lv[i], c
        if inp is not None:
            kk, _, v = inp
            r = rne(v, (ch.bypass[1] if kk == 0 else ch.point[kk]) - self.lsb[-1])
            self.y = -r if ng else r
        self.lv = nxt


def registers(w: int, mode: str = "paper", pipe: int = 0) -> list[dict]:
    """Every register of the unit with its width (rtl/pdct_rotf.v)."""
    ch = CHAINS[mode]
    lsb, msb = ch.lsb, ch.msb
    uses = lambda u, j: any(op is not None and op[0] == u for k in (1, 2, 3) for op in ch.ops[k][j:]) \
        or (u == A and j < ch.bypass[0])                                          # noqa: E731
    rows = []
    for lvl, j in enumerate(ch.cuts[pipe], start=1):
        rows.append({"level": lvl, "name": "k", "bits": 2})
        bits = w + msb[j] - lsb[j]
        if j == ch.n:
            _, low, groups = last_level(ch)
            bits += len(groups) - low
        rows.append({"level": lvl, "name": f"v{j}", "bits": bits})
        for u in [A, B] + list(range(1, j)):
            if uses(u, j):
                nm = {A: "A", B: "B"}.get(u, f"v{u}")
                rows.append({"level": lvl, "name": nm, "bits": w if u < 0 else w + msb[u] - lsb[u]})
    rows.append({"level": len(ch.cuts[pipe]) + 1, "name": "y", "bits": w})
    return rows


# ============================================================================ Verilog
def _w(x: int) -> str:
    return "W" if x == 0 else f"W{x:+d}"


def _module_body(mode: str) -> list[str]:
    """Statements of one constant set of pdct_rotf; PIPE switches the register levels."""
    ch = CHAINS[mode]
    n, lsb, msb = ch.n, ch.lsb, ch.msb
    byp_op, byp_s = ch.bypass
    zeros = {p: zero_cut(ch, p) for p in ch.cuts}
    first_zero = min(zeros.values())
    width = lambda j: _w(msb[j] - lsb[j])                                          # noqa: E731
    weight = lambda u: 0 if u < 0 else lsb[u]                                      # noqa: E731
    names = {A: "a", B: "b"}
    o: list[str] = []
    P = o.append

    def uses(u, j):
        return any(op is not None and op[0] == u for k in (1, 2, 3) for op in ch.ops[k][j:]) or \
            (u == A and j < byp_op)

    def vec(sel):                              # bit j - 1: position j (after adder j)
        return f"{n}'b" + "".join("1" if sel(j) else "0" for j in range(n, 0, -1))
    cuts, clears = [], []
    for p in ch.cuts:
        cond = f"PIPE == {p} ? " if p != max(ch.cuts) else ""
        end = " :" if cond else ";"
        cuts.append(cond + vec(lambda j: j in ch.cuts[p]) + end)
        clears.append(cond + vec(lambda j: j == zeros[p]) + end)
    P("// register after adder j if REG[j-1]; for k = 0 the value restarts from zero where CLR[j-1]")
    P(f"localparam [{n - 1}:0] REG = " + ("\n" + " " * 21).join(cuts))
    if len(set(zeros.values())) == 1:
        clears = [vec(lambda j: j == first_zero) + ";"]
    P(f"localparam [{n - 1}:0] CLR = " + ("\n" + " " * 21).join(clears))
    kk, cur = "k", "a"
    reg = {A: "a", B: "b"}
    for j in range(n):
        # ------------------------------------------------------------ adder j + 1
        ops = {k: ch.ops[k][j] for k in (1, 2, 3)}
        spec, constant = sign_spec(mode, 0, j + 1)
        has_b = any(op is not None and op[0] == B for op in ops.values())
        lows = [weight(op[0]) + op[1] for op in ops.values() if op is not None]
        if j + 1 == byp_op:
            lows.append(byp_s)
        lo, lo_out, cl = min(lows), lsb[j + 1], lsb[j]
        dw = _w(msb[j + 1] - lo)
        text = "; ".join(f"COR.{k} " + ("idle" if op is None else ("+ " if op[2] > 0 else "- ") +
                                        names.get(op[0], f"v{op[0]}") + f" 2^{op[1]}") for k, op in ops.items())
        P(f"// ---- adder {j + 1}: {text}")
        cw = msb[j] - lsb[j]                   # width of v_j over W
        direct = f"$signed({cur}[{_w(cw - 1)}:{lo - cl}])" if lo > cl else (f"{cur} <<< {cl - lo}" if lo < cl else cur)
        P(f"wire signed [{dw}-1:0] d{j + 1} = {direct};")
        P(f"reg signed [{dw}-1:0] e{j + 1};")
        P(f"wire signed [{dw}-1:0] s{j + 1};")
        c = f"1'b{spec[0]}" if constant else f"sg[{j}]"
        fill = f"{{({dw}){{{c}}}}}"

        def arm(op):
            if op is None:                     # adds zero: ~0 + 1 when the sign input is 1
                if constant:
                    return f"e{j + 1} = {'~0' if spec[0] else '0'};"
                return f"e{j + 1} = {fill};" if has_b else f"e{j + 1} = 0;"
            u, s, g = op
            sh = weight(u) + s - lo
            uw = 0 if u < 0 else msb[u] - lsb[u]
            ew = msb[j + 1] - lo                # a longer word only has copies of its sign above the adder
            name = f"{reg[u]}[{_w(ew - 1)}:0]" if uw > ew else reg[u]
            t = f"e{j + 1} = {name};" + (f" e{j + 1} = e{j + 1} <<< {sh};" if sh else "")
            if u == B:
                return t + f" e{j + 1} = e{j + 1} ^ {fill};"
            return t + (f" e{j + 1} = ~e{j + 1};" if g < 0 else "")
        arms = {k: arm(ops[k]) for k in (1, 2, 3)}
        if j + 1 == byp_op:
            arms[0] = arm((A, byp_s, 1))
        elif j + 1 > first_zero:
            arms[0] = arm(None)
        else:                                  # not used for k = 0: share the arm that saves a select bit
            arms[0] = arms[2] if arms[1] == arms[3] else arms[1]
        P("always @(*) begin")
        P(f"    case ({kk})")
        for k in (1, 2, 3, 0):
            P(f"    {'default' if k == 0 else f'2{chr(39)}d{k}'}: begin {arms[k]} end")
        P("    endcase")
        P("end")
        P(f"pdct_add #(.N({dw})) u_add{j + 1} (.d(d{j + 1}), .e(e{j + 1}), .c({c}), .s(s{j + 1}));")
        # ------------------------------------------------------------ register level after adder j + 1
        q = j + 1
        parts = [f"s{q}"]
        if lo > cl:
            parts.append(f"{cur}[{lo - cl - 1}:0]")
        if min(cl, lo) > lo_out:
            parts.append(f"{min(cl, lo) - lo_out}'b0")
        value_ = f"{{{', '.join(parts)}}}" if len(parts) > 1 else parts[0]
        if q == n:                             # v_n: the kept bits, then one OR per group of lower bits
            _, low, groups = last_level(ch)
            P(f"wire signed [{width(n)}-1:0] vn = {value_};")
            moved = [("v", _w(msb[n] - lsb[n] - low), "vh", f"vn[{_w(msb[n] - lsb[n])}-1:{low}]", "1'b0"),
                     ("t", str(len(groups)), "t", "{" + ", ".join(f"|vn[{hi}:{lo}]" for hi, lo in reversed(groups)) + "}", "1'b0"),
                     ("k", "2", f"k{q}", kk, "1'b0")]
        else:
            moved = [("v", width(q), f"v{q}", value_, f"CLR[{j}] && {kk} == 2'd0" if q in zeros.values() else "1'b0"),
                     ("k", "2", f"k{q}", kk, "1'b0")]
        nreg = {q: f"v{q}"}
        for u in [A, B] + list(range(1, q)):
            if uses(u, q):
                nm = names.get(u, f"v{u}_") + str(q)
                moved.append((nm, "W" if u < 0 else width(u), nm, reg[u], "1'b0"))
                nreg[u] = nm
        for tag, wd, out, src, clr in moved:
            sgn = "" if tag in "kt" else "signed "
            P(f"wire {sgn}[{wd}-1:0] {out};")
            P(f"pdct_reg #(.N({wd}), .REG(REG[{j}])) r{q}_{tag} (.clk(clk), .rst(rst), .en(en), "
              f".clr({clr}), .d({src}), .q({out}));")
        reg, kk, cur = nreg, f"k{q}", f"v{q}"
    # ---------------------------------------------------------------- rounding
    points, low, groups = last_level(ch)
    P("// ---- one rounding, half to even; ng negates the rounded word.  t: the bits below every")
    P("//      rounding position, one OR per group of six")
    P("reg signed [W-1:0] q;")
    P("reg lb, rb;")
    P("always @(*) begin")
    P(f"    case ({kk})")
    steps = sorted(set(points.values()))
    for k in (1, 2, 3, 0):
        p = points[k]
        # the topmost fraction bit that only the largest point has joins the LUT of lb
        extra = f" | vh[{p - 2 - low}]" if p == steps[-1] and p - steps[-2] == 1 else ""
        P(f"    {'default' if k == 0 else f'2{chr(39)}d{k}'}: begin q = vh[{_w(p - low - 1)}:{p - low}]; "
          f"lb = vh[{p - low}]{extra}; rb = vh[{p - 1 - low}]; end")
    P("    endcase")
    P("end")
    terms = ["(|t)"]
    for p0, p1 in zip(steps, steps[1:]):      # bits p0-1 ... p1-2 belong to the fraction of the larger points
        if p1 == steps[-1] and p1 - p0 == 1:
            continue
        ks = [k for k in points if points[k] >= p1]
        rest = [k for k in points if points[k] < p1]
        cond = " || ".join(f"{kk} == 2'd{k}" for k in ks) if len(ks) <= len(rest) else \
            " && ".join(f"{kk} != 2'd{k}" for k in rest)
        terms.append(f"(({cond}) && (|vh[{p1 - 2 - low}:{p0 - 1 - low}]))")
    P(f"wire st = {' || '.join(terms)};")
    P("wire ci = (rb & (lb | st)) ^ ng;                      // rounding increment, or its complement")
    P("wire signed [W-1:0] r;")
    P("pdct_add #(.N(W)) u_round (.d({W{1'b0}}), .e(q ^ {W{ng}}), .c(ci), .s(r));")
    P("pdct_reg #(.N(W)) r_y (.clk(clk), .rst(rst), .en(en), .clr(1'b0), .d(r), .q(y));")
    return o


def verilog(header: str) -> str:
    """rtl/pdct_rotf.v: both constant sets, every pipeline depth."""
    L = [f"// {header}",
         "// Folded rotation unit of the compact 8-point pipeline: one real output per clock.",
         "//   k = 1, 2, 3   y = +-round_half_even(c_A a +- c_B b), COR.k with its RSU and RSD",
         "//   k = 0         y = a (X0 and X4 pass through the same registers)",
         "// The coefficients equal those of pdct_rot (proved in python/pdct/folded.py), and everything",
         "// before the single rounding is exact, so both units give the same words.  Each adder takes",
         "// its first operand straight from a register or an adder and the second from a multiplexer:",
         "// one LUT6 per adder bit (pdct_add).",
         "//   a, b, k   operands of one output                      latency 4 + PIPE enabled clocks",
         "//   sg        sign input of each adder for the clock in which that adder works",
         "//   ng        sign of the output that is rounded in this clock",
         "// k, sg and ng come from the control store (pdct8c_ctrl).",
         "// MODE 0: constants of the paper; MODE 1: fine constants.",
         "// PIPE 0 ... 4: extra register levels between the adders (3 + PIPE levels in front of the",
         "// rounding stage).",
         "module pdct_rotf #(",
         "    parameter W    = 12,",
         "    parameter MODE = 0,",
         "    parameter PIPE = 0",
         ") (",
         "    input  wire                clk,",
         "    input  wire                rst,",
         "    input  wire                en,",
         "    input  wire signed [W-1:0] a,",
         "    input  wire signed [W-1:0] b,",
         "    input  wire [1:0]          k,",
         "    input  wire [8:0]          sg,",
         "    input  wire                ng,",
         "    output wire signed [W-1:0] y",
         ");",
         "    generate"]
    for mid, mode in enumerate(CHAINS):
        L.append(f"    {'if' if mid == 0 else 'end else if'} (MODE == {mid}) begin : g_{mode}")
        L += ["        " + ln.replace("\n", "\n        ") if ln else "" for ln in _module_body(mode)]
    L += ["    end", "    endgenerate", "endmodule", "",
          "// Register with clock enable, or a wire (REG = 0).  clr: synchronous clear with the clock enable.",
          "module pdct_reg #(",
          "    parameter N   = 8,",
          "    parameter REG = 1",
          ") (",
          "    input  wire         clk,",
          "    input  wire         rst,",
          "    input  wire         en,",
          "    input  wire         clr,",
          "    input  wire [N-1:0] d,",
          "    output wire [N-1:0] q",
          ");",
          "    generate if (REG) begin : g_reg",
          "        reg [N-1:0] r;",
          "        always @(posedge clk)",
          "            if (rst || (en && clr)) r <= 0;",
          "            else if (en)            r <= d;",
          "        assign q = r;",
          "    end else begin : g_wire",
          "        assign q = d;",
          "    end endgenerate",
          "endmodule", ""]
    return "\n".join(L)
