# RTL (Verilog-2005)

| Module | Role |
|---|---|
| `pdct8_core.v` | the 8-point processor: input alignment, four stages, fill counter and output index. Parameters `W` (word length), `MODE` (0 the paper's constants, 1 the fine constants), `B_IN`, `F_IN` (input format) |
| `pdct8_stage1.v` | stage 1: 7-register line L7, registers R1 and R2, butterfly, output multiplexer |
| `pdct8_stage2.v` | stage 2: safe scaling ÷2 (von Neumann rounding), 4-register feedback line F4, butterfly |
| `pdct8_stage3.v` | stage 3: ÷2, or ×0.1011₂ on x″4 and x″7 (`pdct_ss2`), 2-register line L2, Q1, Q2, butterfly |
| `pdct8_stage4.v` | stage 4: 9-register line DL with taps 1, 4, 7, 9; the shared rotation unit (`pdct_rot`); RE and IM lines; output multiplexer |
| `pdct_rot.v` | shared rotation unit: scale-up → PA → Gaussian-integer rotation → PB → scale-down and round half to even → PC. **Generated** by `python -m pdct emit` from `python/pdct/rotator.py` |
| `pdct_ss2.v` | √2/2 constant of stage 3, exact product, round half to odd. **Generated** |
| `pdct8_2d.v` | the 8 × 8 2-D processor: row core, 64-word transpose memory with alternating address maps, column core. Parameters `W`, `MODE` |

Interface of `pdct8_core`: `in_valid` is the clock enable of every register and controller, so
the input may pause on any clock; `in_data` is a signed sample (8 bits by default); after 19
enabled clocks `out_valid` rises and `out_data` carries X0, X1, … X7 of each frame in order, with
`out_index` = k. The outputs are the orthonormal DCT divided by √2 with F = W − 9 fraction bits.
`pdct8_2d` returns the 2-D coefficients X(u, v), v outer, u inner, divided by 2 with W − 10
fraction bits, 103 enabled clocks after the first pixel.

Simulation: `python3 scripts/run_rtl.py` (Icarus Verilog) runs the self-checking test benches
in `sim/` against every streamed vector set. Synthesis: `scripts/vivado_synth.tcl` (Artix-7
XC7A25T, out of context). There is no 16-point RTL in this repository.
