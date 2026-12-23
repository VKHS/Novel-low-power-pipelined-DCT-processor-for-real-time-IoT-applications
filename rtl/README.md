# RTL (Verilog-2005)

No vendor primitives, no include files. Add `rtl/*.v`, and `rtl/axis/pdct_axis.v` for stream ports, to any
project; [`examples/`](../examples) shows how.

| Top module | Role |
|---|---|
| `axis/pdct_axis.v` | either processor behind AXI4-Stream ports. Parameters `TWOD` (0: 8 points, 1: 8 × 8 blocks), `UNSIGNED` (subtract 128) and those below |
| `pdct8_core.v` | the 8-point processor: input alignment, pipeline, output valid and index |
| `pdct8_2d.v` | the 8 × 8 processor: row core, 64-word transpose memory with alternating address maps, column core |
| `pdct8_selftest.v` | the 8-point processor with an on-chip self-test. **Generated** |

| Parameter | Values |
|---|---|
| `W` | word length, 8 … 16 |
| `MODE` | 0 the paper's constants, 1 the fine constants |
| `ARCH` | 1 compact architecture (default), 0 the pipeline as drawn in Fig. 5 of the paper; same words, same clocks |
| `PIPE` | 0 … 4 extra register levels in the rotation unit of `ARCH` 1; latency 19 + `PIPE` (8 × 8: 103 + 2 `PIPE`) |
| `B_IN`, `F_IN` | input format of `pdct8_core`: integer and fraction bits (8, 0) |

| `ARCH` 1 | Role |
|---|---|
| `pdct8_compact.v` | the four stages and the pipeline |
| `pdct_rotf.v` | folded rotation unit: one chain of shift-add stages, one real output per clock. **Generated** by `python -m pdct emit` from `python/pdct/folded.py` |
| `pdct8c_ctrl.v` | phase counter and control store. **Generated** from `python/pdct/compact8.py` |
| `pdct_add.v` | adder written so that synthesis tools use one LUT per bit |

| `ARCH` 0 | Role |
|---|---|
| `pdct8_stage1.v` | 7-register line L7, registers R1 and R2, butterfly, output multiplexer |
| `pdct8_stage2.v` | safe scaling ÷2 (von Neumann rounding), 4-register feedback line F4, butterfly |
| `pdct8_stage3.v` | ÷2, or ×0.1011₂ on x″4 and x″7 (`pdct_ss2`), 2-register line L2, Q1, Q2, butterfly |
| `pdct8_stage4.v` | 9-register line DL with taps 1, 4, 7, 9; the shared rotation unit (`pdct_rot`); RE and IM lines; output multiplexer |
| `pdct_rot.v` | complex rotation unit: scale-up → PA → Gaussian-integer rotation → PB → scale-down and round half to even → PC. **Generated** from `python/pdct/rotator.py` |
| `pdct_ss2.v` | √2/2 constant of stage 3, exact product, round half to odd. **Generated** |

Interface of `pdct8_core`: `in_valid` is the clock enable of every register and controller, so the input may
pause on any clock; `in_data` is a signed sample (8 bits by default); after 19 + `PIPE` enabled clocks
`out_valid` rises and `out_data` carries X0, X1, … X7 of each frame in order, with `out_index` = k. The outputs are the
orthonormal DCT divided by √2 with F = W − 9 fraction bits. `pdct8_2d` returns the coefficients X(u, v), v outer, u inner,
divided by 2 with W − 10 fraction bits. The last outputs leave when more samples enter; `pdct_axis` takes care of that.

Simulation: `python3 scripts/run_rtl.py` (Icarus Verilog) runs the self-checking test benches in `sim/` against every
streamed vector set, the stream wrapper and the self-test; `python3 scripts/lint_rtl.py` lints 40 configurations with
Verilator. Area and clock with open tools: [`docs/evaluation.md`](../docs/evaluation.md); with Vivado:
`scripts/vivado_synth.tcl` (Artix-7 XC7A25T, out of context). There is no 16-point RTL in this repository.
