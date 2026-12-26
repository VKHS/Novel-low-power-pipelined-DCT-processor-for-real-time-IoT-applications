# Implementation details

This document describes the processor as it is built in this repository: number formats,
rounding, the flow graph, the per-clock schedule of every stage, the register plan, the shared
rotation unit and its constants, the 2-D processor, the 16-point processor, and the compact
architecture that the RTL uses by default. The Python models in `python/pdct` are the reference; the
RTL, HLS and MATLAB code reproduce them bit for bit and (RTL, HLS) clock for clock.
[`docs/results.md`](results.md) lists the accuracy, [`docs/evaluation.md`](evaluation.md) area, clock,
energy and the tests on public data. Two chapters show the design at work:
[`docs/clock_by_clock.md`](clock_by_clock.md) follows one frame through every register, and
[`docs/fpga.md`](fpga.md) shows the processor on the Artix-7.

The RTL holds two architectures with the same words on the same clocks: `ARCH = 0` is the pipeline
as drawn in Fig. 5 of the paper (sections 4 to 6), `ARCH = 1` the compact architecture (section 11).

## 1. Number format

| Quantity | Value |
|---|---|
| input | signed integer of `B_IN` bits (8 for a pixel minus 128) with `F_IN` fraction bits (0) |
| internal words | `W` bits, two's complement, `F = W − B_IN − 1` fraction bits |
| input alignment | shift left by `F − F_IN`; for `W = 8` (`F = −1`) the input is rounded by one bit with the safe-scaling rule |
| 8-point output | orthonormal DCT divided by √2, `F` fraction bits |
| 16-point output | orthonormal DCT divided by 2, `F` fraction bits |
| 8 × 8 2-D output | rows: DCT/√2 with `W − 9` fraction bits; the column core reads them as 9 integer bits (`B_IN = 9`, `F_IN = W − 9`), so the coefficients are the orthonormal 2-D DCT divided by 2 with `W − 10` fraction bits |

The two safe-scaling divisions by 2 (stages 2 and 3) and the √2/2 factor keep every node inside
its W bits: `pytest python/tests/test_core8.py -k range` scans near-corner and random inputs for
W = 8 … 16 and both constant sets, and the tightest node reaches its limit exactly. In the
16-point processor the stage-5 sums before the √2/2 factor need one more bit; the RTL-free models
carry it, and the scan records it (`overflow.stage5_internal_fill` in the build record).

## 2. Rounding rules

| Where | Rule | Hardware |
|---|---|---|
| safe scaling ÷2 (stages 2, 3; input at W = 8; column-core input) | von Neumann: `(z ≫ 1) | (z & 1)`, i.e. round half to odd for one bit | wiring and one OR gate |
| ×0.1011₂ (or the fine 6-term constant) on x″4 and x″7 | exact shift-add product, then round half to odd | the adders of the product plus the rounding increment |
| rotation outputs | one rounding after the scale-down, half to even | one increment per output |

All three are unbiased on symmetric inputs; `python/tests/test_fixedpoint.py` checks them against
exact fractions. The results page and `pdct.evidence.controls` replace each rule by a cheaper one
(truncation, half up) and show that the golden vectors notice.

## 3. Flow graph

The modified Loeffler graph of Fig. 3 of the paper, with the pairing that the in-order stream
gives (`python/pdct/flowgraph.py`, drawn in `figures/signal_flow_graph.png`):

| Stage | Outputs |
|---|---|
| 1 | x′0 = x0 + x7, x′7 = x0 − x7; x′1 = x1 + x2, x′2 = x1 − x2; x′3 = x3 + x4, x′4 = x3 − x4; x′5 = x5 + x6, x′6 = x5 − x6 |
| 2 (after ÷2) | x″1 = x′1 + x′5, x″5 = x′1 − x′5; x″2 = x′2 + x′6, x″6 = x′2 − x′6; x″0 = x′3 + x′0, x″3 = x′3 − x′0; x″4 = x′4; x″7 = x′7 |
| 3 (after ÷2; x″4, x″7 × √2/2) | x‴0 = x″1 + x″0, x‴1 = x″0 − x″1; x‴2 = x″2 + x″4, x‴4 = x″4 − x″2; x‴5 = x″5 + x″7, x‴7 = x″7 − x″5; x‴3 = x″3; x‴6 = x″6 |
| 4 | X0 = x‴0, X4 = x‴1; COR.1 (−π/16, gain 1) on x‴5 + j x‴2 gives X1 = Re, X7 = −Im; COR.2 (π/8, gain √2) on x‴3 + j x‴6 gives X2 = −Re, X6 = −Im; COR.3 (3π/16, gain 1) on x‴7 + j x‴4 gives X3 = Re, X5 = Im |

The outputs are the orthonormal DCT divided by √2. Each butterfly subtracts the later operand of
the stream from the earlier one (stages 1 and 2) or the earlier from the later (stage 3), which is
what one adder/subtractor pair with fixed wiring does; the remaining signs are taken by the
scale-down constants (negation of X7, negative D for COR.2). The rotations of Loeffler's odd part
move behind the butterflies at the price of the √2/2 on x″4 and x″7; the docstring of
`flowgraph.py` carries the derivation.

## 4. Schedule of the 8-point pipeline (Fig. 5)

Every stage has a 3-bit controller; stage s works on phase `(t − OFFSET[s]) mod 8` of the
enabled-clock count t, with `OFFSET = {1: 0, 2: 3, 3: 8, 4: 11}`. All registers and controllers
advance only when `in_valid` is 1. Latency: 3 + 5 + 3 + 8 = 19 enabled clocks from x0 to X0.

**Stage 1** (input x at phase n):

| n | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| butterfly operand a | R1 | R1 | R1 | R1 | R1 | R1 | R1 | L7 tap 7 (x0) |
| R1 ← | hold | x1 | x1 − x2 | x3 | x3 − x4 | x5 | x5 − x6 | x0 − x7 |
| O1 ← | R2 (x′0) | R1 (x′7) | a + x (x′1) | R1 (x′2) | a + x (x′3) | R1 (x′4) | a + x (x′5) | R1 (x′6) |

R2 ← x0 + x7 at n = 7. Output order from clock 3: x′1 x′2 x′3 x′4 x′5 x′6 x′0 x′7.

**Stage 2** (y = O1 ÷ 2, a₂ = F4 tap 4): at phases 0–3 and 7 F4 ← y and O2 ← a₂; at phases 4–6
F4 ← a₂ − y and O2 ← a₂ + y. Output order from clock 8: x″1 x″2 x″0 x″4 x″5 x″6 x″3 x″7.

**Stage 3** (z = O2 ÷ 2, or O2 × 0.1011₂ at phases 3 and 7; a₃ = Q1 at phase 7, L2 tap 2 otherwise):

| k | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| O3 ← | Q2 | Q1 | a₃ + z | a₃ + z | Q1 | z | z | a₃ + z |
| Q1 ← | hold | hold | z − a₃ | hold | z | hold | hold | z − a₃ |
| Q2 ← | hold | hold | hold | z − a₃ | hold | hold | hold | hold |

Output order from clock 11: x‴0 x‴2 x‴1 x‴6 x‴3 x‴5 x‴4 x‴7.

**Stage 4** (w = O3; DL is a 9-register line; phase j):

| j | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| rotation start (PA ← RSU) | | | | | COR.2 on (w, DL tap 1) | COR.1 on (w, DL tap 4) | | COR.3 on (w, DL tap 1) |
| OUT ← | PC.re (X1) | RE tap 2 (X2) | PC.re (X3) | DL tap 9 (X4) | PC.im (X5) | IM tap 6 (X6) | IM tap 6 (X7) | DL tap 7 (X0) |

PA, PB and PC are the registers after the scale-up, the Gaussian rotation and the scale-down; a
rotation started at phase s is in PC at phase s + 3. RE (2 registers) and IM (6 registers) delay
the real and imaginary outputs of PC into output order. The rotation unit is busy three clocks in
eight. Output order from clock 19: X0 … X7.

`figures/pipeline_timing.png` draws this schedule for four frames and a run with input pauses;
`pdct.pipeline8` is the register-level model, `rtl/pdct8_stage*.v` the RTL.

## 5. Register plan of the pipeline of Fig. 5 (W = 12, paper's constants)

| Stage | Registers | Bits |
|---|---|---|
| 1 | L7 (7 × W), R1, R2, O1, controller | 123 |
| 2 | F4 (4 × W), O2, controller | 63 |
| 3 | L2 (2 × W), Q1, Q2, O3, controller | 63 |
| 4 | DL (9 × W), PA (2 × 17), kA, kB, PB (2 × 23), PC (2 × W), RE (2 × W), IM (6 × W), OUT, controller | 327 |
| control | fill counter and output index | 8 |
| total | | 584 |

The rotation unit's PA carries the scale-up guard bits (G = 5 for the paper's constants), PB the
product of the Gaussian rotation before the scale-down; `pdct.analysis.register_inventory` lists
every register for any W and both constant sets.

## 6. Rotation unit and constants

One datapath serves COR.1, COR.2 and COR.3: the scale-up `U_k` (RSU, exact, G guard bits),
the Gaussian-integer rotation `R = a_k P − b_k Q, I = b_k P + a_k Q` (shift-add), the scale-down
`D_k` (RSD, E guard bits) with the output signs, and one rounding. The index k travels with the
data (kA, kB). `rtl/pdct_rot.v` is generated from `python/pdct/rotator.py`.

| Rotation | Paper's constants: a + jb | U | D (real part) | Fine constants: a + jb | U | D |
|---|---|---|---|---|---|---|
| COR.1 (−π/16, gain 1) | 10 − j2 | 2⁻¹ + 2⁻³ | 2⁻³ + 2⁻⁵ (imaginary: −D) | 191 − j38 | 2⁻⁷ | 2⁻¹ + 2⁻³ + 2⁻⁵ + 2⁻¹⁰ + 2⁻¹⁴ (imaginary: −D) |
| COR.2 (π/8, gain √2) | 50 + j21 | 2⁻¹ + 2⁻² + 2⁻⁴ + 2⁻⁵ | −2⁻⁵ + 2⁻¹² + 2⁻¹³ | 268 + j111 | 2⁻⁸ | −1 − 2⁻² + 2⁻⁹ − 2⁻¹⁵ |
| COR.3 (3π/16, gain 1) | 50 + j33 | 2⁻² + 2⁻³ + 2⁻⁴ + 2⁻⁵ | 2⁻⁵ + 2⁻⁸ + 2⁻¹¹ | 431 + j288 | 2⁻⁹ | 1 − 2⁻⁶ + 2⁻⁸ − 2⁻¹¹ − 2⁻¹⁴ |
| stage-3 constant (√2/2) | 0.1011₂ = 0.6875 | | | 0.70709228515625 (6 terms) | | |

The Gaussian integers of the paper's set are those of Table 1; RSU-1, RSU-2, RSU-3 and RSD-1 are
those of Fig. 6. RSD-2 and RSD-3 as drawn in Fig. 6 give gains 20 % above and 18 % below the gains
the flow graph needs at any binary point (`python -m pdct info`, `figures/rotation_unit.png`);
this repository uses the three-term scale-downs above, which keep the shift-add structure and
give gain errors of −0.074 % and +0.097 %.

The fine constants are a second set chosen for this repository: Gaussian integers of larger
radius with a single power of two as scale-up. Their angle errors are below 4·10⁻⁵ rad and their
gain errors below 2·10⁻⁵; with them the same datapath reaches 85 dB SQNR at W = 16 and exact
8-bit reconstruction of every photograph from W = 14 on (8 × 8 blocks). They show where the
accuracy of the datapath ends; with the paper's constants the 1-D SQNR levels off at 36.3 dB
from W = 11, set by the 0.1011₂ approximation of √2/2 (−2.8 %).

## 7. 8 × 8 2-D processor

`rtl/pdct8_2d.v`, `pdct.pipeline2d`: the row core takes the pixels of each block in raster order;
its outputs go to a 64-word memory with one port. On every valid row output the memory reads the
old word and writes the new one at the same address; the address is the counter i for even
blocks and `{i[2:0], i[5:3]}` for odd blocks, so the row order of one block is the column order of
the next and no second buffer is needed. The column core starts after the first read and gets
the memory word one clock later (register MR). Latency: 19 (rows) + 64 (one block in memory) + 1
(MR) + 19 (columns) = 103 clocks; then one coefficient per clock, X(u, v) with v outer and u inner.
The column core's input is the row output read as 9 integer bits, rounded by one bit with the
safe-scaling rule. `figures/processor_2d.png` shows the address maps and the block timeline.

## 8. 16-point processor

`pdct.core16`, `matlab/pdct16_fixed.m`, `hls pdct16_top` (no RTL here). Stage 1 forms
s(n) = x(n) + x(15 − n) and d(n) = x(n) − x(15 − n). The even outputs X(2k) are the 8-point
processor applied to s/2 (stages 2–5). The odd half is a DCT-IV of d computed as a folded FFT:
e = d/2; the pairs (e3, e4) and (e1, e6) are combined and scaled by √2/2 (with a further ÷2), the
others halved; four rotations in the shared unit A of stage 4 (Table 2 angles: π/32 as 10 + j,
5π/32 as 50 + j27, −13π/32 as 3 − j10, −π/32 as 10 − j, each with gain √2/2) produce
p and q terms; stage 5 forms X1, X15, X13, X3 as sums and X9, X7, X5, X11 as √2/2-scaled sums and
differences, while the three 8-point rotations (unit B) finish the even half. Outputs are the
orthonormal DCT divided by 2. `figures/dct16_architecture.png` shows the structure.

## 9. Generated files and configuration

| File | Generated by | Content |
|---|---|---|
| `rtl/pdct_rot.v`, `rtl/pdct_ss2.v` | `python -m pdct emit` | rotation unit and √2/2 constant of `ARCH = 0` for both constant sets (`MODE` parameter) |
| `rtl/pdct_rotf.v`, `rtl/pdct8c_ctrl.v` | `python -m pdct emit` | folded rotation unit and control store of `ARCH = 1` for both constant sets and every `PIPE` |
| `rtl/pdct8_selftest.v` | `python -m pdct emit` | processor with on-chip self-test and the signatures of every word length |
| `hls/src/pdct_consts.h`, `matlab/pdct_consts.m` | `python -m pdct emit` | the same constants for HLS and MATLAB |
| `vectors/*` | `python -m pdct vectors` | golden vectors of every set |

`pytest python/tests/test_generated.py` fails when a generated file differs from a fresh run.
W is a parameter of the RTL (`W`), a macro of the HLS code (`PDCT_W`) and an argument of the
MATLAB and Python functions; the constant set is `MODE` / `PDCT_MODE` / `mode` (0 or "paper",
1 or "fine"). The RTL has two more parameters, `ARCH` (section 11) and `PIPE` (0 … 4, extra register
levels of the compact architecture).

## 10. Differences from the paper's implementation

| Item | Paper | This repository |
|---|---|---|
| latency of the 8-point processor | 51 clocks (Table 3) | 19 clocks (the schedule above) |
| RSD-2, RSD-3 | as drawn in Fig. 6 | three-term scale-downs with the gains the graph needs (section 6) |
| 16-point processor | RTL on the FPGA (Table 4) | Python, MATLAB and HLS; no RTL |
| rotation unit | complex, three rotations in eight clocks (Fig. 5) | the same (`ARCH = 0`), or one real output per clock (`ARCH = 1`, section 11) |
| FPGA figures | Tables 3 and 4 (Vivado) | open tools ([evaluation](evaluation.md)); Vivado pending (`scripts/vivado_synth.tcl`) |

## 11. Compact architecture (`ARCH = 1`)

![Compact architecture](../figures/compact_architecture.png)

The pipeline of Fig. 5 computes both outputs of a rotation at once and uses its rotation unit in
three clocks of eight. An 8-point frame needs six rotation outputs and two words that pass (X0, X4):
eight words in eight clocks. One shift-add path that delivers **one real output per clock** is
therefore busy in every clock, and the second path, its registers and the output delay lines go.
Four changes make this work; none touches a rounding step, so every word and every clock stays:

1. **Stage 4 folds the rotation unit.** X0 … X7 are computed one after the other. The operands wait
   in a 4-word line and four hold registers.
2. **The stages subtract later − earlier.** The arriving word then always enters the carry chain
   directly and the stored word comes from a multiplexer in the same LUT. Differences travel
   negated; rounding half to even is odd-symmetric, so the rounding stage can put the sign back.
3. **Stage 2 finishes the √2/2 product of stage 3.** 11 z / 16 = (z + 3 z / 8) / 2: register H holds
   3 z / 8, and the output adder of stage 2, idle at that time, adds z.
4. **One control store.** A 3-bit phase counter c and one registered bit per control signal, loaded
   with the entry of the next phase from an 8-entry table, replace the four stage controllers.

`python/pdct/compact8.py` is the register-level model, `rtl/pdct8_compact.v` the RTL; the control
store `rtl/pdct8c_ctrl.v` is generated from the tables of the model.

### Schedule

Phase c belongs to stages 2 and 4; stages 1 and 3 run three phases ahead (n = c + 3).

| Stage | Rule |
|---|---|
| 1 | a = x0 (last word of L7) at n = 7, else the sample before. R2 ← x + a; R1 ← x − a (held at n = 0). O1 ← R2 at n = 0, x + a at n = 2, 4, 6, R1 otherwise. Order: x′1 −x′2 x′3 −x′4 x′5 −x′6 x′0 −x′7 |
| 2 | y = O1 ÷ 2, a = last word of F4. c = 4, 5, 6: F4 ← y − a, O2 ← (a + y) ÷ 2. c = 3, 7: F4 ← y, O2 ← (a + H) ÷ 2, the √2/2 product. Otherwise F4 ← y, O2 ← a ÷ 2 |
| 3 | a = Q1 at n = 7, last word of L2 at n = 2, 3, else 0. O3 ← Q2 at n = 0, Q1 at n = 1, 4, x + a otherwise; Q1 and Q2 take x − a. Order: x‴0 x‴2 x‴1 x‴6 x‴3 x‴5 x‴4 x‴7 (2, 3, 4, 5, 7 negated) |

Stage 4, w = O3 (`compact8.OPERANDS`, `folded.SCHEDULE`):

| c | 4 | 5 | 6 | 7 | 0 | 1 | 2 | 3 |
|---|---|---|---|---|---|---|---|---|
| output | X0 | X1 | X2 | X3 | X4 | X5 | X6 | X7 |
| rotation | – | COR.1 | COR.2 | COR.3 | – | COR.3 | COR.2 | COR.1 |
| A | LN (x‴0) | LN (x‴2) | HA (x‴3) | w (x‴7) | LN (x‴1) | HA (x‴4) | LN (x‴6) | LN (x‴5) |
| B | – | w (x‴5) | HB (x‴6) | HB (x‴4) | – | HB (x‴7) | HC (x‴3) | HD (x‴2) |

LN shifts only for words it has to keep (c = 0, 1, 2, 3, 5); HA loads x‴3 and x‴4, HB x‴6, x‴4 and
x‴7, HC x‴3, HD x‴2.

![Schedule, adder row and control store](../figures/compact_schedule.png)

(a) The rotation units of both architectures, clock by clock. (b) What every adder of the folded unit
adds for each rotation. (c) The control store. `sg` are the sign inputs of the adders, `ng` is the sign of the
rounding stage; they are shifted by the register levels in front of their adder, so in phase c an adder behind
L levels works on output (c − 4 − L) mod 8.

### Folded rotation unit

Everything before the final rounding is exact, so an output of COR.k is
`round_half_even((c_A A + c_B B) / 2^p)` with integers c_A, c_B that contain the scale-up, the
Gaussian integer and the scale-down of section 6. Any shift-add chain with the same rational
coefficients gives the same word for every input and every W. `python/pdct/folded.py` holds one
chain per rotation in which adder j computes

```
v_j = v_(j-1) ± 2^s v_u          v_0 = A,  v_u = A, B or an earlier v
```

with s, u and the sign chosen by k. The three chains share one row of adders: seven for the paper's
constants (108 adder bits at W = 8), nine for the fine constants (205). X0 and X4 use the row as a
wire: A enters at one adder (shift 11 at adder 6 for the paper's constants) and the value in front of
it is cleared. `pdct.folded.prove` compares the coefficients of all eight outputs with those of
section 6 in rational arithmetic, `experiments/rtl_exhaustive.py` compares the RTL for every pair of
operands at W = 8, 10 and 12.

| `PIPE` | register levels after adder (paper's constants) | (fine constants) | latency |
|---|---|---|---|
| 0 | 2, 5, 7 | 3, 6, 9 | 19 |
| 1 | 1, 3, 5, 7 | 2, 5, 7, 9 | 20 |
| 2 | 1, 3, 5, 6, 7 | 2, 4, 6, 8, 9 | 21 |
| 3 | 1, 2, 3, 5, 6, 7 | 1, 3, 5, 7, 8, 9 | 22 |
| 4 | after every adder | 1, 3, 5, 6, 7, 8, 9 | 23 |

### One LUT per adder bit

A 7-series slice adds one bit with one LUT6 and one carry multiplexer. The direct operand goes to
both, which leaves five LUT inputs for the addend: two data inputs, the two bits of k and a sign
input, or three data inputs and k where the sign follows from k alone. The chain of the paper's
constants is chosen so that no adder needs more. Adders are written as subtractions
(`rtl/pdct_add.v`): synthesis tools keep the operand order of a subtraction but may swap the operands
of an addition, and a swapped adder takes two LUTs per bit.

### Registers (W = 12, paper's constants, `PIPE` = 0)

| Stage | Registers | Bits |
|---|---|---|
| 1 | L7 (7 × W), R1, R2, O1 | 120 |
| 2 | F4 (4 × W), H (W − 2), O2 | 70 |
| 3 | L2 (2 × W), Q1, Q2, O3 | 60 |
| 4 | LN (4 × W), HA, HB, HC, HD, three levels of the rotation unit, output | 225 |
| control | c, 18 control signals, output valid | 23 |
| total | | 498 |

Synthesis removes the bits that are always zero (454 flip-flops remain). `compact8.register_inventory`
lists them for any W, constant set and `PIPE`.

## 12. On-chip self-test

`rtl/pdct8_selftest.v` is the processor with a built-in test: one clock of `test` resets the core and
sends it 512 frames of the PRBS-23 sequence of ITU-T O.150 with pauses, every eighth frame at the ends
of the input range; a CRC-32 register takes every output word with its index. After about 4,720 clocks
`done` rises, and `pass` says whether the signature equals the one of the bit-accurate model
(`python/pdct/bist.py`). Then the ports work as before. The stuck-at faults it finds are counted in
[`docs/evaluation.md`](evaluation.md#5-verification-of-the-rtl); `examples/icebreaker` and `examples/arty_a7` put it on a board.

## 13. AXI4-Stream wrapper

`rtl/axis/pdct_axis.v` gives either processor the usual stream ports: bytes in, coefficients out, TLAST on
both sides, back-pressure. The pipeline moves only when a sample enters, so two things need care:

* **Flush.** The last coefficients of a packet leave only when more samples enter. When nothing
  follows a TLAST, the wrapper feeds whole empty frames until the last coefficient is out; a new packet
  starts at the next frame boundary, at the latest 7 (1-D) or 63 (8 × 8) clocks later. Two one-bit lines
  as long as the pipeline mark which words belong to a packet and which is its last. Packets that follow
  each other directly lose no clock.
* **Short packets.** A packet that ends inside a frame is completed with zero samples.

Back-pressure acts on the clock enable, so no output buffer is needed: `s_axis_tready` depends on
`m_axis_tready` in the same clock, and the output is registered. `sim/tb_pdct_axis.v` checks words, TLAST,
TUSER, the hold rule of the protocol, full throughput, the flush time, short packets and a reset in the
middle of a packet.
