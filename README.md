# Novel low-power pipelined DCT processor for real-time IoT applications

[![ci](https://github.com/VKHS/Novel-low-power-pipelined-DCT-processor-for-real-time-IoT-applications/actions/workflows/ci.yml/badge.svg)](https://github.com/VKHS/Novel-low-power-pipelined-DCT-processor-for-real-time-IoT-applications/actions/workflows/ci.yml)
[![paper](https://img.shields.io/badge/doi-10.1007%2Fs11554--023--01304--9-blue)](https://doi.org/10.1007/s11554-023-01304-9)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Bit-accurate and cycle-accurate models, synthesizable Verilog, Vitis HLS C++ and MATLAB code of
the pipelined DCT processor of

> AbdolVahab Khalili Sadaghiani, Behjat Forouzandeh. **Novel low-power pipelined DCT processor for
> real-time IoT applications.** *Journal of Real-Time Image Processing* 20, 49 (2023).
> [doi:10.1007/s11554-023-01304-9](https://doi.org/10.1007/s11554-023-01304-9)

The processor streams one sample per clock through four pipeline stages (modified Loeffler graph,
multiple-delay-feedback butterflies with safe scaling) into one rotation unit that is shared by the
three rotations of the 8-point DCT; the 16-point processor keeps its seven rotations in two shared
units. This repository builds the 8-point processor, the 8 × 8 2-D processor and the 16-point
processor, checks every implementation against the same golden vectors, and measures accuracy on
twelve photographs at their own sizes and on a resolution ladder from QCIF to 1080p.

**Results page:** [`artifact/index.html`](artifact/index.html) is a self-contained page with every
number of this README, the evidence behind each one and checks that re-run in the browser
(download it and open it; no network access needed). The full tables are in
[`docs/results.md`](docs/results.md); the design is described register by register in
[`docs/implementation.md`](docs/implementation.md).

## At a glance

| | Value | Basis |
|---|---|---|
| 8-point pipeline | one sample per clock in natural order, X0 … X7 in natural order, **19 clocks** latency; the input may pause on any clock | cycle model = bit-accurate model; RTL and HLS test benches |
| 8 × 8 2-D processor | one 64-word single-port transpose memory, **103 clocks** to the first coefficient, then one per clock (1080p: 2,073,600 clocks per frame) | cycle model; RTL and HLS test benches |
| 1-D SQNR, paper's constants | 30.7 dB at W = 8, 36.3 dB from W = 11 on (8-point); 26.7 dB and 31.6 dB (16-point) | 20 000 random frames |
| 1-D SQNR, fine constants | 85.0 dB (8-point) and 79.6 dB (16-point) at W = 16 | same datapath, second constant set |
| 12 photographs, 8 × 8, paper's constants | mean PSNR 31.2 / 43.8 / 53.6 / 58.8 / 58.9 dB, SSIM 0.7369 / 0.9752 / 0.9985 / 0.9997 / 0.9997 at W = 8 / 10 / 12 / 14 / 16 | photographs of 384 × 191 to 1411 × 1411 pixels |
| Fig. 6 of the paper | RSU-1 … 3 and RSD-1 used as drawn; RSD-2 and RSD-3 as drawn are 20 % and 18 % off the gains the graph needs, so this repository uses three-term scale-downs (−0.074 %, +0.097 %) | `python -m pdct info` |
| registers (W = 12) | 584 flip-flops, 31 adders/subtractors, no multiplier | register-level model |
| FPGA (Artix-7 XC7A25T, WL = 8) | the paper: 352 LUT, 440 FF, 0 DSP, 256 MHz, 80 mW (Table 3) | quoted |
| FPGA, this repository's RTL | ${\color{red}\textsf{pending}}$ (`scripts/vivado_synth.tcl`) | not synthesised yet |

## Architecture

### Signal flow graph

![Signal flow graph](figures/signal_flow_graph.png)

The modified Loeffler graph of Fig. 3 of the paper with the operand order of the in-order stream:
stage 1 pairs (x0, x7), (x1, x2), (x3, x4), (x5, x6); stages 2 and 3 divide by two with von Neumann
rounding (`(z ≫ 1) | (z & 1)`) before their butterflies, and stage 3 scales x″4 and x″7 by
0.1011₂ ≈ √2/2; stage 4 is three rotations, COR.1 (−π/16, gain 1), COR.2 (π/8, gain √2) and COR.3
(3π/16, gain 1). Dashed blue edges subtract, or mark outputs that the scale-down negates. The
outputs are the orthonormal DCT divided by √2 (`python/pdct/flowgraph.py`).

### Register-level pipeline

![Register-level architecture](figures/pipeline_architecture.png)

Every register of `rtl/pdct8_core.v`: stage 1 holds x0 in a seven-word line until x7 arrives;
stage 2 is a butterfly with a four-word feedback line, stage 3 one with a two-word line and two
hold registers; stage 4 has a nine-word input line with taps 1, 4, 7 and 9 and **one rotation unit
for all three rotations** (scale-up, Gaussian-integer rotation, scale-down, each followed by a
register), whose outputs are put into order by a two-word and a six-word line. Four 3-bit stage
controllers select the multiplexers; the input valid signal is the clock enable of everything.

### Timing

![Pipeline timing](figures/pipeline_timing.png)

(a) What each stage register sends on, clock by clock, for four frames back to back: the rotation
unit starts COR.2, COR.1 and COR.3 at phases 4, 5 and 7 of its controller and is busy three clocks
in eight. (b) A run of the cycle-accurate model with input pauses: every register holds while the
input pauses, so the output keeps its order and its latency in enabled clocks.

### Shared rotation unit and its constants

![Rotation unit](figures/rotation_unit.png)

(a) The datapath shared by the three rotations. (b) The scale-down blocks of Fig. 6 against the
gains the flow graph needs: RSD-1 as drawn gives −0.41 %, RSD-2 and RSD-3 as drawn +20 % and −18 %
at the best binary point; the scale-downs used here give −0.074 % and +0.097 %. (c) Angle errors of
the 8- and 16-point rotations for both constant sets. (d) Shift-add terms per rotation.

The **paper's constants** are the Gaussian integers of Table 1 (10 − j2, 50 + j21, 50 + j33) and the
shift sets of Fig. 6. The **fine constants** (191 − j38, 268 + j111, 431 + j288, a single power of
two as scale-up, a six-term √2/2) are a second set chosen for this repository to show where the
datapath's accuracy ends; every result below is given for both.

## 2-D and 16-point processors

![8 × 8 2-D processor](figures/processor_2d.png)

The 8 × 8 processor (`rtl/pdct8_2d.v`) feeds the row pipeline's outputs into a 64-word memory with
one port: each clock it reads the old word and writes the new one at the same address, and the
address map alternates between raster (b) and transposed (c) order from block to block, so the
row order of one block is the column order of the next. (d) Blocks back to back: 19 + 64 + 1 + 19 =
103 clocks to the first coefficient, then one coefficient per clock.

![16-point processor](figures/dct16_architecture.png)

The 16-point processor (`python/pdct/core16.py`, `matlab/pdct16_fixed.m`, HLS `pdct16_top`)
computes the even half with the 8-point pipeline on s(n)/2 and the odd half as a DCT-IV by a
folded FFT, with four rotations (Table 2 angles π/32, 5π/32, −13π/32, −π/32) in the unit of stage 4
and the three 8-point rotations in the unit of stage 5. There is no 16-point RTL in this repository.

## Accuracy

![Accuracy against word length](figures/accuracy.png)

(a, b) 1-D SQNR on 20 000 random 8-bit frames: with the paper's constants it stops rising at
W = 11; the 0.1011₂ approximation of √2/2 (−2.8 %) sets that level (47.2 dB with √2/2 exact). The
fine constants gain about 6 dB per bit up to 85 dB. (c) Mean PSNR of the 12 photographs; triangles
mark word lengths at which every photograph is reconstructed exactly. (d, e) Mean SSIM beside the
values the paper reports in Tables 6 and 7 for BSD-100 (quoted; another image set). (f) RMS error of
the coefficients.

| W | 8-point, paper's | 8-point, fine | 16-point, paper's | 16-point, fine |
|---:|---:|---:|---:|---:|
| 8 | 30.71 dB | 32.11 dB | 26.74 dB | 28.38 dB |
| 10 | 35.86 dB | 45.71 dB | 31.19 dB | 41.43 dB |
| 12 | 36.32 dB | 62.24 dB | 31.60 dB | 56.43 dB |
| 14 | 36.34 dB | 74.19 dB | 31.61 dB | 68.42 dB |
| 16 | 36.34 dB | 85.00 dB | 31.61 dB | 79.55 dB |

## Photographs at several sizes

![Twelve photographs](figures/photographs.png)

Twelve photographs from the scikit-image sample data at their own sizes, from 384 × 191 (page) to
1411 × 1411 (retina), converted to 8-bit luma; sizes that are not multiples of the block are padded
by repeating the edge. Each image is transformed block by block by the processor model and
reconstructed by a double-precision inverse DCT rounded to 8 bits.

| W | 8 × 8, paper's | 8 × 8, fine | 16 × 16, paper's | 16 × 16, fine |
|---:|---:|---:|---:|---:|
| 8 | 31.21 dB / 0.737 | 31.23 dB / 0.737 | 24.89 dB / 0.494 | 24.89 dB / 0.495 |
| 10 | 43.82 dB / 0.975 | 44.11 dB / 0.975 | 37.39 dB / 0.902 | 37.58 dB / 0.903 |
| 12 | 53.64 dB / 0.998 | 56.91 dB / 0.999 | 47.81 dB / 0.993 | 50.05 dB / 0.994 |
| 14 | 58.84 dB / 1.000 | exact | 53.42 dB / 0.999 | 71.39 dB / 1.000 |
| 16 | 58.93 dB / 1.000 | exact | 54.10 dB / 0.999 | exact |

Mean PSNR / mean SSIM; per-photograph values are in [`docs/results.md`](docs/results.md) and on the
results page.

![Error maps](figures/error_maps.png)

Reconstruction minus original on a detail of `chelsea`: at W = 8 the error is rounding noise of a
few grey levels everywhere; at W = 12 the paper's constants leave errors along edges (the constant
errors scale with the AC coefficients), the fine constants almost none.

![Resolution ladder](figures/resolution_ladder.png)

The same scenes at QCIF, CIF, VGA, 720p and 1080p (centre crop, Lanczos resampling). (b) At W = 8
rounding dominates and PSNR stays near 31 dB, but SSIM falls with the frame size because the
blocks of a larger frame are smoother. (c) At W = 16 PSNR rises with the frame size: the remaining
error of the paper's constants grows with the AC content of a block. (d) Frames per second of the
8 × 8 processor if its clock counts are run at the 256 MHz the paper reports for its 8-point design
(Table 3); the clock frequency of this repository's RTL is pending.

![Zonal compression](figures/zonal_compression.png)

Zonal compression (the k lowest-frequency coefficients of each block in zig-zag order, 64:k and
256:k) from the processor's coefficients at W = 12: the result is within 0.144 dB of double
precision at every ratio.

## Implementation details

![Switching activity and registers](figures/switching_activity.png)

(a–c) Register bits that change per clock, by stage, for rows of a photograph and for random
samples, measured on the cycle-accurate model: a switching-activity measure that relates to
dynamic power (not a power measurement). Stage 4, with its delay lines and the wide registers of
the rotation unit, holds most of the switching. (d) Flip-flops per stage for W = 8, 12, 16 (408,
584, 760).

| Stage | Latency | Storage | Adders/subtractors (paper's constants) |
|---|---:|---|---:|
| 1 | 3 | 7-word line, R1, R2 | 2 |
| 2 | 5 | ÷2 (one OR gate), 4-word feedback line | 2 |
| 3 | 3 | ÷2 or ×0.1011₂, 2-word line, Q1, Q2 | 5 |
| 4 | 8 | 9-word line; PA, PB, PC; 2- and 6-word output lines | 22 |
| total | 19 | 584 flip-flops at W = 12 | 31 |

The per-clock tables of every stage, the register plan, the constants and the differences from
the paper's implementation (for example a latency of 19 clocks against the 51 of Table 3) are in
[`docs/implementation.md`](docs/implementation.md).

### FPGA figures

| Design (Artix-7 XC7A25T, WL = 8) | DSP | LUT | FF | Latency (clocks) | Clock (MHz) | Power (mW) |
|---|---:|---:|---:|---:|---:|---:|
| 8-point, the paper (Table 3, quoted) | 0 | 352 | 440 | 51 | 256 | 80 |
| 16-point, the paper (Table 4, quoted) | 0 | 468 | 621 | 89 | 198 | 112 |
| 8-point, this repository's RTL | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ | 19 | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ |

`vivado -mode batch -source scripts/vivado_synth.tcl` synthesises, places and routes
`pdct8_core` out of context and writes the utilisation, timing and power reports;
`artifact/data/fpga_measured.template.json` says how to carry them to the results page.

## Verification

![Verification flow](figures/verification_flow.png)

All implementations are checked against the same **golden vectors** (`vectors/`, 10 sets,
9,216 output words): 8-point streams at W = 8, 10, 12, 16 with both constant sets, 8 × 8 2-D
streams and 16-point frames. The streamed sets include input pauses, and the test benches check
the clock of the first output as well as every word.

| Implementation | Check | Where |
|---|---|---|
| Python bit-accurate models | write the vectors; reference DCT and flow graph against the definition | `pytest python/tests` |
| Python cycle-accurate models | equal to the bit-accurate models on every vector set | `pytest python/tests` |
| RTL | Icarus Verilog test benches on every streamed set; Verilator lint | CI job `rtl`, `python3 scripts/run_rtl.py` |
| HLS | C simulation of every set with the stand-in and the official `ap_int` headers | CI job `hls-csim`, `python3 scripts/run_hls_csim.py` |
| MATLAB | `run_tests` under Octave | CI job `octave` |
| results page | a JavaScript model of the pipeline written for the page replays every set in the browser | CI job `artifact`, `node artifact/tests/selfcheck.js` |
| ONNX graphs | every set word for word in ONNX Runtime and in the repository's interpreter of the graphs; graphs and HDF5 files equal a rebuild | CI job `models`, `python3 scripts/make_models.py --check` |

Faults injected into the models (a wrong constant, a cheaper rounding rule, a wrong delay-line tap,
a swapped output; in the page model also a clock enable tied high) must make vector sets fail;
they do, in the Python models (`pdct.evidence.controls`) and in the page model. `python3 scripts/make_artifact.py --check`
recomputes every number of the results page and compares it with what is committed.

## Model files: ONNX and HDF5

Every processor is also a pair of model files in [`models/`](models)
([index](models/README.md), [documentation](docs/models.md)):

* **12 ONNX graphs** (opset 18): the 8- and 16-point processors and the 2-D processors on 8 × 8 and
  16 × 16 blocks with both constant sets, bit-accurate (185 to 943 nodes), and the double-precision
  DCT-II references. Inputs `x` (samples) and `W` (word length 8 … 24); outputs `X`, the
  processor's words, and `X_dct` on the orthonormal scale. Every node is one adder, wiring shift,
  constant product or rounding step of the hardware, named after its place in the architecture;
  the rounding rules are ONNX local functions built from standard operators.
* **4 HDF5 files**, one per processor and constant set: the exact and effective transform
  matrices, the architecture (pipeline stages, registers, adders, rotation units), the latency, the
  operation inventory, the paper's FPGA measurements, accuracy and experiment results, the golden
  vectors and both graphs embedded.

![Interface of the graphs and the rounding functions](figures/onnx_functions.png)

**Interface of the graphs and the rounding functions.** (a) W sets only the input alignment and the
output scale; the arithmetic between is the same for every W. (b)–(d) The rounding rules as stored
in the files, node by node: von Neumann rounding, round half to odd, round half to even.

![The ONNX graph of the 8-point processor](figures/onnx_graph_dct8.png)

**The ONNX graph of the 8-point processor**, every node grouped by its place in the architecture:
alignment to W, the four pipeline stages, the three rotations of the shared rotation unit, output.

![Nodes of the 16-point graph by scope](figures/onnx_scopes.png)

**Nodes of the 16-point graph by scope**: box width = nodes; levels = the even 8-point part with its
stages and rotation unit, the rotations O1 … O4, the √2/2 scalings and the alignment.

![Effective transforms from the graphs](figures/effective_transform.png)

**Effective transforms from the graphs.** Every rounding replaced by the exact scaling gives the
linear map the constants realise; its SQNR limit equals the SQNR measured at W = 24 within 0.02 dB.

```python
import numpy as np, onnxruntime as ort
proc = ort.InferenceSession("models/onnx/pdct8_paper.onnx")
x = np.loadtxt("vectors/p8_paper_w12_in.txt", dtype=np.int32, ndmin=2)
X, X_dct = proc.run(None, {"x": x, "W": np.array(12, dtype=np.int64)})   # X = vectors/p8_paper_w12_out.txt
```

All 10 vector sets (9,216 words) come out of the graphs bit for bit in ONNX Runtime 1.29.0 and in
the repository's own interpreter of the graphs; `python3 scripts/make_models.py --check` repeats
the replay and compares the files with a rebuild.

![How the model files are made and checked](figures/model_files.png)

## Quick start

```bash
git clone https://github.com/VKHS/Novel-low-power-pipelined-DCT-processor-for-real-time-IoT-applications.git
cd Novel-low-power-pipelined-DCT-processor-for-real-time-IoT-applications
pip install -e "python[test,figures]"

bash scripts/smoke_test.sh        # everything the installed tools can run (Python, g++, Icarus, Octave, Node)
python -m pdct info               # constants, Fig. 6 note, SQNR against W
```

```python
import numpy as np
from pdct import core8, dct2d, reference
from pdct.core8 import Config

x = np.array([[52, 55, 61, 66, 70, 61, 64, 73]]) - 128
X = core8.dct8_fixed(x, Config(w=12, mode="paper"))   # integers: DCT/sqrt(2) with F = 3 fraction bits
print(X, core8.dct8_approx(x, Config(w=12)), reference.dct(x))
```

| Command | Does |
|---|---|
| `make test` | unit tests, generated files and vectors up to date, build record fresh |
| `make rtl` / `make hls` / `make matlab` | every vector set through Icarus Verilog / HLS C simulation / Octave |
| `make figures` | `figures/*.png` |
| `make models` / `make models-check` | ONNX graphs and HDF5 files of every processor / compare them with a rebuild and replay every vector set |
| `make artifact` / `make check` | rebuild / recompute and compare the results page and `docs/results.md` |
| `vitis_hls -f hls/run_hls.tcl` | HLS C simulation, synthesis and IP export of `pdct8_top` |
| `vivado -mode batch -source scripts/vivado_synth.tcl` | FPGA resources, timing and power of `pdct8_core` |

## Repository layout

```
python/pdct/      bit-accurate models (core8, core16, dct2d), cycle-accurate models (pipeline8,
                  pipeline2d), constants (rotator), code generation (emit), vectors, experiments
                  (analysis, images), build record (evidence)
python/tests/     unit tests
rtl/              Verilog: pdct8_core, stages 1-4, generated rotation unit and constant, pdct8_2d
sim/              self-checking test benches (Icarus Verilog)
hls/              Vitis HLS kernels, C test benches, run_hls.tcl
matlab/           bit-accurate MATLAB / Octave functions and run_tests
vectors/          golden vectors and manifest
models/           ONNX graphs and HDF5 files of every processor, with their index (scripts/make_models.py)
artifact/         results page (index.html), its sources, data and self-check
figures/          figures of this README (scripts/make_figures.py)
docs/             results.md (generated), implementation.md, models.md
scripts/          figure, page, report and model-file builders; RTL and HLS runners; smoke test; Vivado flow
```

## Citation

```bibtex
@article{KhaliliSadaghiani2023PipelinedDCT,
  author  = {Khalili Sadaghiani, AbdolVahab and Forouzandeh, Behjat},
  title   = {Novel low-power pipelined {DCT} processor for real-time {IoT} applications},
  journal = {Journal of Real-Time Image Processing},
  volume  = {20},
  pages   = {49},
  year    = {2023},
  doi     = {10.1007/s11554-023-01304-9}
}
```

## License

MIT, see [LICENSE](LICENSE).
