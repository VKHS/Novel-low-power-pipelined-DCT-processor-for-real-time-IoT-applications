# MATLAB / GNU Octave

Bit-accurate functions of the processor; `run_tests` checks them against every vector set.

| Function | Role |
|---|---|
| `pdct8_fixed(X, w, mode, b_in, f_in)` | 8-point processor on the rows of `X` (outputs DCT/√2 with F = W − b_in − 1 fraction bits) |
| `pdct16_fixed(X, w, mode)` | 16-point processor on the rows of `X` (outputs DCT/2) |
| `pdct2d_fixed(B, w, mode)` | 8 × 8 2-D processor; `B` holds one block per row in raster order, the result one block per row with v outer, u inner |
| `pdct8_graph`, `pdct_rotate`, `pdct_ss2`, `pdct_align` | the flow graph, the rotation unit, the stage-3 constant, the input alignment |
| `pdct_rno`, `pdct_rne`, `pdct_terms` | rounding (half to odd / von Neumann, half to even) and shift-add terms |
| `pdct_ref` | orthonormal DCT in double precision |
| `pdct_consts.m` | constants of both sets, **generated** by `python -m pdct emit` |
| `run_tests.m` | every vector set, the accuracy at several word lengths, full-scale DC |

```matlab
addpath('matlab'); run_tests
```
or `octave --no-gui --eval "addpath('matlab'); run_tests"`.
