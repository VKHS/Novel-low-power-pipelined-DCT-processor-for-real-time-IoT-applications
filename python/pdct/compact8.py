"""The compact architecture of the 8-point processor, register for register (rtl/pdct8_compact.v).

Same input order, output order, words and clocks as the pipeline of Fig. 5 (``pipeline8``): one
sample per enabled clock in, X0 ... X7 out, first output after LATENCY = 19 enabled clocks.  Four
changes take the area down; none of them touches a rounding step:

1. stage 4 computes one real output per clock on the folded rotation unit (``folded``) instead
   of a real and an imaginary output at once; the output delay lines RE and IM disappear;
2. the stages subtract later - earlier, so the arriving word is always the direct operand of
   the carry chain and the stored word comes from a multiplexer in the same LUT; the words that
   are differences arrive negated at stage 4 (``folded.NODE_SIGN``), whose rounding stage puts
   the signs back;
3. the sqrt(2)/2 product of stage 3 moves to the output adder of stage 2:
   z c = (z + r z / 2^(S2-1)) / 2 with r = 3 (paper) or 3393 (fine); r z is formed one clock
   earlier from the feedback line, so the adder of the butterfly also finishes the product;
4. one 3-bit counter C and a control store (one 8-entry table per control signal, registered)
   drive the whole pipeline: rtl/pdct8c_ctrl.v is generated from ``control_tables``.

Register plan (words of W bits unless noted):

stage 1  L7: 7-register line     R1: differences     R2: x0 + x7     O1
stage 2  F4: 4-register feedback line     H: r z / 2^(S2-1) (W - 2 bits)     O2 (already scaled)
stage 3  L2: 2-register line     Q1, Q2: differences and x''5     O3
stage 4  LN: 4-register line that shifts only for words it has to keep (tap: its last register)
         HA (x'''3, x'''4), HB (x'''6, x'''4, x'''7), HC (x'''3), HD (x'''2)
         folded rotation unit (3 register levels and the output register)
control  C: phase of stages 2 and 4 (stages 1 and 3 run three phases ahead), the registered
         control signals, V: counter of the first three wraps of C (output valid)
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .core8 import Config, align_input
from .fixedpoint import rno
from .folded import CHAINS, SCHEDULE, FoldedRotator, level, negate_spec, registers as rotator_registers, sign_spec
from .pipeline8 import LATENCY, P

RESET_C = 5                        # phase of the first enabled clock after reset
#: stage 4, operand multiplexers per phase: output computed, source of A, source of B
OPERANDS = {4: (0, "LN3", None), 5: (1, "LN3", "IN"), 6: (2, "HA", "HB"), 7: (3, "IN", "HB"),
            0: (4, "LN3", None), 1: (5, "HA", "HB"), 2: (6, "LN3", "HC"), 3: (7, "LN3", "HD")}
B_CODE = {"IN": 0, "HB": 1, "HC": 2, "HD": 3}

#: control signal -> (phases in which it is 1, don't-care phases, what it does)
SIGNALS = {
    "n7": ((4,), (), "x7 / x''7 arrive: stage 1 pairs with L7, stage 3 with Q1; HC, HD load"),
    "n0": ((5,), (), "stage 1 sends R2 and holds R1; stage 3 sends Q2"),
    "n23": ((7, 0), (), "stage 3 pairs with L2; Q2 loads"),
    "n14": ((6, 1), (), "stage 3 sends Q1; operand A from HA"),
    "q1w": ((7, 1, 4), (6,), "Q1 loads"),
    "scale": ((3, 7), (), "stage 2 finishes the sqrt(2)/2 product"),
    "fly": ((4, 5, 6), (), "stage 2 butterfly"),
    "ax": ((7,), (), "operand A from the stage input"),
    "bs1": ((2, 3), (0, 4), "operand B: 00 input, 01 HB, 10 HC, 11 HD"),
    "bs0": ((6, 7, 1, 3), (0, 4), ""),
    "k1": ((6, 7, 1, 2), (), "COR.k, upper bit (lower bit: C[0])"),
    "lnw": ((0, 1, 2, 3, 5), (), "LN0 - LN2 shift"),
}


def _fill(ones, dc) -> int:
    """8-bit table (bit c = value in phase c) with the don't-cares set for the fewest inputs."""
    best = None
    dc = sorted(dc)
    for m in range(1 << len(dc)):
        t = sum(1 << c for c in ones) | sum(1 << c for i, c in enumerate(dc) if m >> i & 1)
        support = sum(any((t >> c & 1) != (t >> (c ^ b) & 1) for c in range(8)) for b in (1, 2, 4))
        key = (support, bin(t).count("1"), t)
        if best is None or key < best[0]:
            best = (key, t)
    return best[1]


def control_tables(mode: str = "paper", pipe: int = 0) -> dict:
    """Every control signal as an 8-bit table indexed by the phase C of the clock in which it acts.

    ``sg0`` ... ``sg8`` are the sign inputs of the adders of the rotation unit and ``ng`` the sign
    of its rounding stage; an adder on register level L works on output (C - 4 - L) mod 8.
    """
    t = {name: _fill(ones, dc) for name, (ones, dc, _) in SIGNALS.items()}
    ch = CHAINS[mode]

    def shifted(spec, lvl):
        ones = [(o + 4 + lvl) % P for o in range(P) if spec[o] == 1]
        dc = [(o + 4 + lvl) % P for o in range(P) if spec[o] is None]
        return _fill(ones, dc)
    for j in range(9):
        t[f"sg{j}"] = shifted(sign_spec(mode, pipe, j + 1)[0], level(ch, pipe, j + 1)) if j < ch.n else 0
    t["ng"] = shifted(negate_spec(mode), len(ch.cuts[pipe]))
    return t


def ss2_split(mode) -> tuple[int, int]:
    """(r, S): the stage-3 constant c / 2^S2 written as (1 + r / 2^S) / 2 with S = S2 - 1."""
    c = sum(g << (mode.S2 - sh) for sh, g in mode.ss2)
    return c - (1 << (mode.S2 - 1)), mode.S2 - 1


@dataclass
class State:
    L7: list = field(default_factory=lambda: [0] * 7)
    R1: int = 0
    R2: int = 0
    O1: int = 0
    F4: list = field(default_factory=lambda: [0] * 4)
    H: int = 0
    O2: int = 0
    L2: list = field(default_factory=lambda: [0] * 2)
    Q1: int = 0
    Q2: int = 0
    O3: int = 0
    LN: list = field(default_factory=lambda: [0] * 4)
    HA: int = 0
    HB: int = 0
    HC: int = 0
    HD: int = 0
    C: int = RESET_C
    V: int = 0
    FULL: int = 0                  # PIPE > 0: V == 3, delayed by PIPE clocks (shift register)


class Compact8:
    """Register-level model with the port behaviour of ``pipeline8.Pipeline8``.

    ``pipe`` adds register levels to the rotation unit (latency + pipe).
    """

    def __init__(self, cfg: Config = Config(), pipe: int = 0):
        self.cfg, self.mode, self.pipe = cfg, cfg.M, pipe
        self.s = State()
        self.unit = FoldedRotator(cfg.w, cfg.mode, pipe)
        self.latency = LATENCY + pipe
        self.r, self.rs = ss2_split(self.mode)
        self.tables = control_tables(cfg.mode, pipe)

    def valid(self) -> bool:
        return bool(self.s.FULL >> (self.pipe - 1) & 1) if self.pipe else self.s.V == 3

    def step(self, x: int, en: bool = True):
        s = self.s
        out = (self.unit.y, self.valid())
        if not en:
            return out[0], False
        c = s.C
        ctl = {name: t >> c & 1 for name, t in self.tables.items()}
        # ---------------- stage 1
        v = int(align_input(int(x), self.cfg))
        a1 = s.L7[6] if ctl["n7"] else s.L7[0]
        sm, df = v + a1, v - a1
        o1 = s.R2 if ctl["n0"] else (sm if c & 1 else s.R1)
        r1 = s.R1 if ctl["n0"] else df
        # ---------------- stage 2: s = a + addend (+ sticky), then / 2 with the dropped bit ORed in
        xs = rno(s.O1, 1)
        a2 = s.F4[3]
        sticky = 1 if ctl["scale"] and (a2 & ((1 << self.rs) - 1)) else 0
        sm2 = a2 + (s.H if ctl["scale"] else (xs if ctl["fly"] else 0)) + sticky
        o2 = (sm2 >> 1) | (sm2 & 1 & (1 - sticky))
        f4 = [xs - (a2 if ctl["fly"] else 0)] + s.F4[:3]
        h = (self.r * s.F4[2]) >> self.rs
        # ---------------- stage 3
        x3 = s.O2
        a3 = s.Q1 if ctl["n7"] else (s.L2[1] if ctl["n23"] else 0)
        sm3, df3 = x3 + a3, x3 - a3
        o3 = s.Q2 if ctl["n0"] else (s.Q1 if ctl["n14"] else sm3)
        q1 = df3 if ctl["q1w"] else s.Q1
        q2 = df3 if ctl["n23"] else s.Q2
        # ---------------- stage 4
        w = s.O3
        a = w if ctl["ax"] else (s.HA if ctl["n14"] else s.LN[3])
        b = (w, s.HB, s.HC, s.HD)[2 * ctl["bs1"] + ctl["bs0"]]
        k = 2 * ctl["k1"] + (c & 1)
        ln = ([w, s.LN[0], s.LN[1]] if ctl["lnw"] else s.LN[:3]) + [s.LN[2]]
        ha = w if (c & 5) == 4 else s.HA
        hb = w if c & 2 else s.HB
        hc, hd = (w, s.LN[2]) if ctl["n7"] else (s.HC, s.HD)
        # ---------------- clock edge
        self.unit.step(a, b, k, [ctl[f"sg{j}"] for j in range(9)], ctl["ng"])
        s.L7, s.R1, s.R2, s.O1 = [v] + s.L7[:6], r1, sm, o1
        s.F4, s.H, s.O2 = f4, h, o2
        s.L2, s.Q1, s.Q2, s.O3 = [x3, s.L2[0]], q1, q2, o3
        s.LN, s.HA, s.HB, s.HC, s.HD = ln, ha, hb, hc, hd
        s.FULL = (s.FULL << 1 | int(s.V == 3)) & ((1 << self.pipe) - 1)
        if c == 7 and s.V != 3:
            s.V += 1
        s.C = (c + 1) % P
        return out


def run_frames(frames, cfg: Config = Config(), gaps=None, pipe: int = 0):
    """``pipeline8.run_frames`` on the compact architecture."""
    m = Compact8(cfg, pipe)
    stream = [int(v) for f in frames for v in f] + [0] * m.latency
    out, clk, i = [], 0, 0
    while i < len(stream):
        en = not (gaps and clk in gaps)
        y, valid = m.step(stream[i] if en else 0, en)
        if valid:
            out.append(y)
        if en:
            i += 1
        clk += 1
    return [out[i:i + 8] for i in range(0, 8 * len(frames), 8)], clk


def register_inventory(w: int = 12, mode: str = "paper", pipe: int = 0) -> list[dict]:
    """Every register of the compact pipeline with its width."""
    rows = [
        (1, "L7", "top line: x0 waits for x7", 7, w), (1, "R1", "differences", 1, w), (1, "R2", "x0 + x7", 1, w),
        (1, "O1", "stage output", 1, w),
        (2, "F4", "feedback line (pairs four apart)", 4, w), (2, "H", "addend r z / 2^S of the \u221a2/2 product", 1, w - 2),
        (2, "O2", "stage output, scaled for stage 3", 1, w),
        (3, "L2", "feedback line (pairs two apart)", 2, w), (3, "Q1", "x'''1, x''5, x'''7", 1, w),
        (3, "Q2", "x'''4", 1, w), (3, "O3", "stage output", 1, w),
        (4, "LN", "input line, one tap", 4, w), (4, "HA HB HC HD", "operand hold registers", 4, w)]
    regs = rotator_registers(w, mode, pipe)
    for lvl in sorted({r["level"] for r in regs}):
        rr = [r for r in regs if r["level"] == lvl]
        rows.append((4, f"unit level {lvl}", " ".join(r["name"] for r in rr), 1, sum(r["bits"] for r in rr)))
    t = control_tables(mode, pipe)
    rows += [(0, "C", "phase counter of all stages", 1, 3),
             (0, "control", "registered control signals", 1, sum(1 for v in t.values() if v not in (0, 255))),
             (0, "V", "output valid", 1, 2 + pipe)]
    return [{"stage": st, "name": nm, "role": role, "count": c, "bits": b, "total_bits": c * b}
            for st, nm, role, c, b in rows]


# ============================================================================ Verilog
def verilog_ctrl(header: str) -> str:
    """rtl/pdct8c_ctrl.v: phase counter and control store."""
    tab = {(m, p): control_tables(m, p) for m in CHAINS for p in CHAINS[m].cuts}
    base = tab[("paper", 0)]
    L = [f"// {header}",
         "// Control store of the compact 8-point pipeline: one phase counter and one registered",
         "// signal per 8-entry table.  Bit c of a table is the value of the signal in phase c; the",
         "// register is loaded with the entry of the next phase, so no decoder sits in a data path.",
         "// Phase c belongs to stages 2 and 4; stages 1 and 3 run three phases ahead (n = c + 3).",
         "//",
         "//   signal  phases (c)        use"]
    for name, (ones, _, use) in SIGNALS.items():
        if use:
            on = " ".join(str(c) for c in range(8) if base[name] >> c & 1)
            L.append(f"//   {name:6s}  {on:16s}  {use}")
    L += ["//   sg      see SG            sign inputs of the adders of pdct_rotf",
          "//   ng      see NG            sign of the rounding stage of pdct_rotf",
          "module pdct8c_ctrl #(",
          "    parameter MODE = 0,",
          "    parameter PIPE = 0",
          ") (",
          "    input  wire       clk,",
          "    input  wire       rst,",
          "    input  wire       en,",
          "    output reg  [2:0] c,           // phase",
          "    output wire       full,        // the pipeline delivers outputs"]
    names = [n for n in SIGNALS if n not in ("bs1", "bs0")]
    L += [f"    output reg        {n}," for n in names]
    L += ["    output reg  [1:0] bs,",
          "    output reg  [8:0] sg,",
          "    output reg        ng",
          ");"]
    for n in SIGNALS:
        L.append(f"    localparam [7:0] T_{n.upper():6s}= 8'h{base[n]:02x};")
    sel = "    localparam [71:0] SG = "
    vals = []
    for (m, p), t in tab.items():
        v = sum(t[f"sg{j}"] << (8 * j) for j in range(9))
        vals.append((f"MODE == {list(CHAINS).index(m)} && PIPE == {p}", v, t["ng"]))
    L.append(sel + " :\n                            ".join(
        [f"({c}) ? 72'h{v:018x}" for c, v, _ in vals[:-1]]) + f" :\n                            72'h{vals[-1][1]:018x};")
    L.append("    localparam [7:0]  NG = " + " :\n                            ".join(
        [f"({c}) ? 8'h{g:02x}" for c, _, g in vals[:-1]]) + f" :\n                            8'h{vals[-1][2]:02x};")
    def load(phase, ind):
        out = [f"{ind}c     <= {phase};"]
        out += [f"{ind}{n:5s} <= T_{n.upper()}[{phase}];" for n in names]
        out += [f"{ind}bs    <= {{T_BS1[{phase}], T_BS0[{phase}]}};",
                f"{ind}for (j = 0; j < 9; j = j + 1) sg[j] <= SG[8 * j + {phase}];",
                f"{ind}ng    <= NG[{phase}];"]
        return out
    L += ["    localparam [2:0] C0 = 3'd5;     // phase of the first clock after reset",
          "    wire [2:0] nx = c + 3'd1;",
          "    integer j;",
          "    always @(posedge clk) begin",
          "        if (rst) begin"]
    L += load("C0", "            ")
    L += ["        end else if (en) begin"]
    L += load("nx", "            ")
    L += ["        end",
          "    end",
          "",
          "    // the first output leaves in the clock after the third wrap of c, PIPE clocks later",
          "    reg [1:0] v;",
          "    always @(posedge clk) begin",
          "        if (rst) v <= 2'd0;",
          "        else if (en && c == 3'd7 && v != 2'd3) v <= v + 2'd1;",
          "    end",
          "    generate if (PIPE == 0) begin : g_v",
          "        assign full = (v == 2'd3);",
          "    end else begin : g_vp",
          "        reg [PIPE-1:0] fp;",
          "        integer i;",
          "        always @(posedge clk)",
          "            if (rst) fp <= 0;",
          "            else if (en) begin",
          "                fp[0] <= (v == 2'd3);",
          "                for (i = 1; i < PIPE; i = i + 1) fp[i] <= fp[i - 1];",
          "            end",
          "        assign full = fp[PIPE-1];",
          "    end endgenerate",
          "endmodule",
          ""]
    return "\n".join(L)
