# Novel low-power pipelined DCT processor for real-time IoT applications

[![ci](https://github.com/VKHS/Novel-low-power-pipelined-DCT-processor-for-real-time-IoT-applications/actions/workflows/ci.yml/badge.svg)](https://github.com/VKHS/Novel-low-power-pipelined-DCT-processor-for-real-time-IoT-applications/actions/workflows/ci.yml)
[![paper](https://img.shields.io/badge/doi-10.1007%2Fs11554--023--01304--9-blue)](https://doi.org/10.1007/s11554-023-01304-9)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/VKHS/Novel-low-power-pipelined-DCT-processor-for-real-time-IoT-applications/blob/main/notebooks/quick_tour.ipynb)
[![Open in GitHub Codespaces](https://img.shields.io/badge/Codespaces-open-24292f?logo=github)](https://codespaces.new/VKHS/Novel-low-power-pipelined-DCT-processor-for-real-time-IoT-applications)

**A discrete cosine transform in hardware from adders and shifts only: one sample in and one
coefficient out in every clock, 227 LUTs, no DSP block, 284 MHz on an Artix-7.** Synthesizable
Verilog for 8 points and for 8 × 8 blocks, with Python, MATLAB, HLS C++ and ONNX models that return
the same words bit for bit. It builds on the processor of
[the paper of the same name](https://doi.org/10.1007/s11554-023-01304-9) by A. Khalili Sadaghiani and
B. Forouzandeh (*Journal of Real-Time Image Processing*, 2023).

![An 8-point DCT, clock by clock: samples enter on the left, meet in one adder pair per stage, turn in one rotation unit and leave as coefficients](animations/01_pipeline.svg)

Three frames of eight pixels inside the processor. Each card is a word in a register: its bars show how the eight samples enter
it, its number is its value. After the last stage the bars are the cosines of the DCT.
[Follow one frame through every register](docs/clock_by_clock.md), or send your own samples through it on the
[results page](#quick-start). All animations as SVG, MP4 and GIF: [`animations/`](animations/README.md).

[Quick start](#quick-start) · [Use it in your design](examples/README.md) · [Clock by clock](docs/clock_by_clock.md) ·
[On the FPGA](#on-the-fpga) · [Demos](demo/README.md) · [Architecture](#architecture) · [Evaluation](docs/evaluation.md) ·
[All chapters](docs/README.md) · [Paper](#citation) · [Contribute](CONTRIBUTING.md)

## Why this core

**Small, fast, and no multiplier.** 8-point DCT of 8-bit samples, one sample per clock:

| Design | LUT | FF | DSP | Clock (MHz) | Energy per sample (pJ) |
|---|---:|---:|---:|---:|---:|
| **this repository**, `PIPE = 4` | **227** | 459 | **0** | **284** | **54.9** |
| **this repository**, `PIPE = 0` | **225** | 336 | **0** | 180 | 57.1 |
| conventional even–odd DCT, LUT multipliers | 742 | 256 | 0 | 156 | 68.0 |
| conventional even–odd DCT, DSP slices | 117 | 192 | 4 | 248 | – |
| the paper, Table 3 (quoted: Vivado, XC7A25T) | 352 | 440 | 0 | 256 | – |

LUT and FF: Yosys. Clock: nextpnr on an Artix-7 XC7A50T-1, median of five placement seeds. Energy: gate-level
simulation in SkyWater 130 nm standard cells before placement. Every number is written by a script in
[`experiments/`](experiments/README.md); [`docs/evaluation.md`](docs/evaluation.md) has all configurations. With 16-bit words the
core needs 589 against 1,623 LUTs; in standard cells the conventional design is the smaller one there.

**Exact, and tested like it.** Two hardware architectures and the Python, C++, MATLAB, ONNX and JavaScript models return the same words:

| Test of the Verilog | Size | Errors |
|---|---:|---:|
| every pair of operands through both rotation units, W = 8, 10, 12 | 505,151,402 outputs | 0 |
| random frames, pauses and resets, two architectures side by side | 207,498,822 words | 0 |
| whole photographs through the 8 × 8 processor | 21,550,848 coefficients | 0 |

**Good enough to replace the exact DCT.** As the DCT of a standard JPEG encoder, the 12-bit processor changes the
bit rate at equal quality by −0.55 % against double precision (24 Kodak pictures). On BSD-100 its reconstruction has
an SSIM of 0.999.

![A photograph goes through the Verilog, pixel by pixel, and comes back from its coefficients](animations/04_photograph.gif)

**Ready to drop in.** Verilog-2005 without vendor primitives, [AXI4-Stream ports](examples/README.md#axi4-stream), a
[FuseSoC](pdct.core) description, a [cocotb](examples/cocotb) test bench, an on-chip self-test, and examples for two boards:
[iCEBreaker](examples/icebreaker) with open tools and [Arty A7](examples/arty_a7) with the FPGA family of the paper.

## Quick start

In the browser: [open the notebook in Colab](https://colab.research.google.com/github/VKHS/Novel-low-power-pipelined-DCT-processor-for-real-time-IoT-applications/blob/main/notebooks/quick_tour.ipynb)
(a photograph, a JPEG file and the Verilog simulation, about a minute). On your machine:

```bash
git clone https://github.com/VKHS/Novel-low-power-pipelined-DCT-processor-for-real-time-IoT-applications.git pdct
cd pdct
pip install -e "python[test,figures]"

python3 demo/01_one_frame.py             # eight samples on their way through the pipeline, clock by clock
python3 demo/run_all.py                  # all eight demos; pictures, JPEG files and a video in demo/out/
bash scripts/smoke_test.sh quick         # models, Verilog, stream wrapper, self-test in a few seconds
```

```python
import numpy as np
from pdct import core8, reference
from pdct.core8 import Config

x = np.array([[52, 55, 61, 66, 70, 61, 64, 73]]) - 128
print(core8.dct8_fixed(x, Config(w=12)))      # the words of the hardware: DCT/√2 with 3 fraction bits
print(core8.dct8_approx(x, Config(w=12)))     # the same as a DCT
print(reference.dct(x))                       # exact
```

In Verilog, with AXI4-Stream ports ([guide](examples/README.md)):

```verilog
pdct_axis #(.TWOD(1), .W(12), .UNSIGNED(1), .PIPE(4)) u_dct (          // 8 x 8 blocks of pixels 0 ... 255
    .aclk(clk), .aresetn(rst_n),
    .s_axis_tdata(pixel), .s_axis_tvalid(pixel_valid), .s_axis_tready(pixel_ready), .s_axis_tlast(last_pixel),
    .m_axis_tdata(coef),  .m_axis_tvalid(coef_valid),  .m_axis_tready(coef_ready),  .m_axis_tlast(last_coef),
    .m_axis_tuser(place)                                               // {v, u}: column and row of the coefficient
);
```

| Command | Does |
|---|---|
| `make quick` / `make smoke` | a few seconds / everything the installed tools can run |
| `make rtl` / `make lint` | every vector set, the stream wrapper and the self-test in Icarus Verilog / Verilator, warnings are errors |
| `make demos` / `make cocotb` | eight demos / the Verilog driven from Python |
| `make board` / `make arty` | iCEBreaker: bitstream and its simulation / Arty A7: simulation of the design and of its netlist |
| `make animations` / `make films` | the animations as SVG / also as MP4 and GIF, drawn from the cycle-accurate models |
| `make experiments-quick` / `make experiments` | short versions / everything behind [`docs/evaluation.md`](docs/evaluation.md) |
| `make test` / `make hls` / `make matlab` / `make models-check` | Python tests / HLS C simulation / Octave / ONNX and HDF5 files |
| `vivado -mode batch -source scripts/vivado_synth.tcl` | resources, timing and power with the tool of the paper |

**Results page:** [`artifact/index.html`](artifact/index.html) is one file: every number of this repository with the evidence
behind it, checks that re-run in your browser, and the picture at the top of this page as an instrument. Play it, step through the
clocks, set the eight samples with sliders, and read all 44 registers. Download the file and open it.

## Architecture

### Signal flow graph

![Signal flow graph](figures/signal_flow_graph.png)

The modified Loeffler graph of Fig. 3 of the paper, for samples that arrive in order. Stages 2 and 3 divide by two
before their butterflies (`(z ≫ 1) | (z & 1)`, unbiased), so no node ever leaves its W bits; stage 3 scales x″4 and x″7 by
0.1011₂ ≈ √2/2; stage 4 is three rotations. The outputs are the orthonormal DCT divided by √2.

### Compact architecture

![Compact architecture](figures/compact_architecture.png)

The default of the RTL (`ARCH = 1`). One chain of seven adders computes one real output per clock, X0 … X7 one after
the other, so it is busy in every clock and takes one LUT per adder bit. The stages subtract later − earlier, which lets the
arriving word enter the carry chain directly; the adder of stage 2 also finishes the √2/2 product of stage 3; one small control
store drives everything. `PIPE = 0 … 4` adds register levels between the adders: up to 284 MHz for four clocks of latency.

![Schedule, adder row and control store](figures/compact_schedule.png)

(a) The rotation unit of Fig. 5 works in three clocks of eight, the folded one in all. (b) What each adder adds for each
rotation. (c) The control store. `pdct.folded.prove` shows in rational arithmetic that both units compute the same outputs, and
the simulation above compares them for every pair of operands.
[`docs/implementation.md`](docs/implementation.md#11-compact-architecture-arch--1) explains every step.

### The pipeline as drawn in the paper

![Register-level architecture](figures/pipeline_architecture.png)

Fig. 5 of the paper, register for register (`ARCH = 0`): the same words on the same clocks in 920 LUTs. Stage 1 holds x0 in a
seven-word line until x7 arrives; stages 2 and 3 are feedback butterflies; stage 4 has a nine-word input line and one complex
rotation unit for all three rotations.

<details>
<summary>All forty words of a frame on one page, timing of the four stages, and the shared rotation unit with its constants</summary>

![One frame, all forty words](figures/word_map.svg)

Every word of one frame with its value, the samples it holds and the clocks in which it waits.
[`docs/clock_by_clock.md`](docs/clock_by_clock.md) has the same as a table, clock for clock, and every register as a file.

![Pipeline timing](figures/pipeline_timing.png)

(a) What each stage register sends on, clock by clock, for four frames back to back. (b) A run with input pauses: every
register holds while the input pauses, so the output keeps its order and its latency in enabled clocks.

![Rotation unit](figures/rotation_unit.png)

(a) The datapath shared by the three rotations. (b) The scale-down blocks of Fig. 6 against the gains the flow graph needs: RSD-1
as drawn gives −0.41 %, RSD-2 and RSD-3 as drawn +20 % and −18 % at the best binary point; the scale-downs used here give −0.074 %
and +0.097 %. (c) Angle errors of the 8- and 16-point rotations for both constant sets. (d) Shift-add terms per rotation.

The **paper's constants** are the Gaussian integers of Table 1 (10 − j2, 50 + j21, 50 + j33) and the shift sets of Fig. 6. The
**fine constants** (191 − j38, 268 + j111, 431 + j288, a single power of two as scale-up, a six-term √2/2) are a second set chosen
for this repository to show where the accuracy of the datapath ends.

</details>

### 8 × 8 and 16 points

![An 8 × 8 block, clock by clock: rows, one memory of 64 words, columns](animations/02_block_8x8.svg)

Three 8 × 8 blocks of a photograph in the 2-D processor. One 8-point processor transforms the rows, a second one the columns. One
memory of 64 words between them is enough, because each new word takes the place of the word that is read in the same clock.

![8 × 8 2-D processor](figures/processor_2d.png)

`rtl/pdct8_2d.v` feeds the row pipeline into a 64-word memory with one port: each clock it reads the old word and writes the
new one at the same address, and the address map alternates between raster (b) and transposed (c) order. (d) 103 clocks to the
first coefficient, then one per clock. At 252 MHz (606 LUTs with the memory, W = 12, `PIPE = 4`) that is 121 frames of
1920 × 1088 pixels per second.

<details>
<summary>The 16-point processor</summary>

![16-point processor](figures/dct16_architecture.png)

`python/pdct/core16.py`, `matlab/pdct16_fixed.m` and the HLS top `pdct16_top` compute the even half with the 8-point pipeline on
s(n)/2 and the odd half as a DCT-IV by a folded FFT, with four rotations in the unit of stage 4 and the three 8-point rotations in
the unit of stage 5. There is no 16-point RTL in this repository.

</details>

## On the FPGA

![Three frames on the silicon of an Artix-7, clock by clock](animations/03_artix7.svg)

The paper implements the processor on an **Artix-7 XC7A25T**. The picture shows this repository's design placed on that family while
three frames of eight pixels pass through it. A cell is lit while it holds or computes a bit of a frame: the samples enter on the
left, and the coefficients leave on the right.

| Artix-7, W = 8 | LUT | FF | Slices | DSP | Clock (MHz) | Latency (clocks) | Power (mW) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 8 points, the paper, XC7A25T with Vivado (Table 3, quoted) | 352 | 440 | – | 0 | 256 | 51 | 80 |
| 16 points, the paper, XC7A25T with Vivado (Table 4, quoted) | 468 | 621 | – | 0 | 198 | 89 | 112 |
| 8 points, `PIPE = 0`, placed on an XC7A50T-1 | 288 | 363 | 147 | 0 | 180 | 19 | – |
| 8 points, `PIPE = 4`, placed on an XC7A50T-1 | 291 | 486 | 161 | 0 | 284 | 23 | – |
| 8 points, `PIPE = 0`, XC7A25T with Vivado | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ | 19 | ${\color{red}\textsf{pending}}$ |
| 8 points, `PIPE = 4`, XC7A25T with Vivado | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ | ${\color{red}\textsf{pending}}$ | 23 | ${\color{red}\textsf{pending}}$ |

LUT and FF after placement, with the registers around the design. `vivado -mode batch -source scripts/vivado_synth.tcl` measures the red
rows: it synthesises, places and routes the core on the device of the paper and writes the reports.

* **4.4 % of the device.** 161 of the 3,650 slices of an XC7A25T, no DSP slice, no block RAM. The 8 × 8 processor with its memory takes 11.0 %.
* **One LUT per adder bit.** Multiplexer, sign and adder of the rotation unit share one 6-input LUT, because the other operand enters
  the carry chain through the bypass pin of the slice.
* **A balanced pipeline.** With `PIPE = 4` the longest path takes 3.52 ns, and in three of five placements it lies in stage 3 instead of the rotation unit.

[`docs/fpga.md`](docs/fpga.md) is the chapter on the device: placement, the longest path step by step, control sets, activity, a power
recipe for Vivado, and constraints for your own design. [`examples/arty_a7`](examples/arty_a7) runs the self-test on an Arty A7-35T.

<details>
<summary>Floorplan, one adder bit in a slice, time budget and area by stage</summary>

![The placed processor](figures/fpga_floorplan.svg)

Every LUT, carry chain and flip-flop at its place, coloured by stage, for `PIPE = 0` and `PIPE = 4`. Black line: the longest path.

![One adder bit of the rotation unit in a slice](figures/fpga_adder_bit.png)

![Time budget, LUTs by stage and share of the device](figures/fpga_budget.png)

</details>

## Evaluation

![Area, clock, energy and fault coverage](figures/evaluation_hardware.png)

(a) LUTs against word length. (b) Where they go: the rotation unit shrinks from 748 to 122. (c) Clock after routing. (d, e) Area and
energy in standard cells. (f) Stuck-at faults found by the vector sets and by the on-chip self-test.

![BSD-100, JPEG and ECG](figures/evaluation_images.png)

(a, b) SSIM on BSD-100, the data set of Tables 6 and 7, beside the values of the paper. (c) PSNR. (d) A standard JPEG encoder with
the processor as its DCT, beside published multiplier-free transforms, read by a standard decoder. (e) Bit rate at equal PSNR.
(f) Five minutes of ECG: at W = 12 the rate stays within 1 % and the error within 0.05 points of double precision, and the same heartbeats are found.

[`docs/evaluation.md`](docs/evaluation.md) has the tables: every word length and pipeline depth, iCE40 and ECP5 devices (53 MHz on an
iCE40 UP5K), standard cells, the tests, and the commands that produce them.

## Accuracy

![Accuracy against word length](figures/accuracy.png)

(a, b) 1-D SQNR on 20 000 random 8-bit frames: with the paper's constants it stops rising at W = 11, because 0.1011₂ is 2.8 % below
√2/2; the fine constants gain about 6 dB per bit up to 85 dB. (c) Mean PSNR of 12 photographs; triangles mark word lengths at which
every photograph is reconstructed exactly. (d, e) Mean SSIM of these photographs. (f) RMS error of the coefficients.

| W | 8-point, paper's | 8-point, fine | 16-point, paper's | 16-point, fine |
|---:|---:|---:|---:|---:|
| 8 | 30.71 dB | 32.11 dB | 26.74 dB | 28.38 dB |
| 10 | 35.86 dB | 45.71 dB | 31.19 dB | 41.43 dB |
| 12 | 36.32 dB | 62.24 dB | 31.60 dB | 56.43 dB |
| 14 | 36.34 dB | 74.19 dB | 31.61 dB | 68.42 dB |
| 16 | 36.34 dB | 85.00 dB | 31.61 dB | 79.55 dB |

### Photographs at several sizes

![Twelve photographs](figures/photographs.png)

Twelve photographs from the scikit-image sample data at their own sizes, 384 × 191 to 1411 × 1411, as 8-bit luma. Mean PSNR / mean
SSIM; the values of every photograph are in [`docs/results.md`](docs/results.md).

| W | 8 × 8, paper's | 8 × 8, fine | 16 × 16, paper's | 16 × 16, fine |
|---:|---:|---:|---:|---:|
| 8 | 31.21 dB / 0.737 | 31.23 dB / 0.737 | 24.89 dB / 0.494 | 24.89 dB / 0.495 |
| 10 | 43.82 dB / 0.975 | 44.11 dB / 0.975 | 37.39 dB / 0.902 | 37.58 dB / 0.903 |
| 12 | 53.64 dB / 0.998 | 56.91 dB / 0.999 | 47.81 dB / 0.993 | 50.05 dB / 0.994 |
| 14 | 58.84 dB / 1.000 | exact | 53.42 dB / 0.999 | 71.39 dB / 1.000 |
| 16 | 58.93 dB / 1.000 | exact | 54.10 dB / 0.999 | exact |

<details>
<summary>Error maps, resolution ladder from QCIF to 1080p, zonal compression, switching activity</summary>

![Error maps](figures/error_maps.png)

Reconstruction minus original on a detail of `chelsea`: at W = 8 the error is rounding noise of a few grey levels everywhere; at
W = 12 the paper's constants leave errors along edges, the fine constants almost none.

![Resolution ladder](figures/resolution_ladder.png)

The same scenes at QCIF, CIF, VGA, 720p and 1080p. (b) At W = 8 rounding dominates and PSNR stays near 31 dB, but SSIM falls with the
frame size because the blocks of a larger frame are smoother. (c) At W = 16 PSNR rises with the frame size. (d) Frames per second at the
256 MHz the paper reports for its 8-point design (Table 3).

![Zonal compression](figures/zonal_compression.png)

The k lowest-frequency coefficients of each block in zig-zag order, 64:k and 256:k, from the processor's coefficients at W = 12: within
0.144 dB of double precision at every ratio.

![Switching activity and registers](figures/switching_activity.png)

(a–c) Register bits that change per clock in the pipeline of Fig. 5, by stage, for rows of a photograph and for random samples, measured on the
cycle-accurate model. (d) Flip-flops per stage for W = 8, 12, 16 (408, 584, 760).

</details>

## Verification

![Verification flow](figures/verification_flow.png)

All implementations are checked against the same **golden vectors** (`vectors/`, 10 sets, 9,216 output words): 8-point streams at
W = 8, 10, 12, 16, 8 × 8 streams and 16-point frames. The streams include input pauses, and the test benches check the clock of the
first output as well as every word.

| Implementation | Check | Where |
|---|---|---|
| Python, bit-accurate | write the vectors; reference DCT and flow graph against the definition | `pytest python/tests` |
| Python, cycle-accurate, both architectures | equal to the bit-accurate models on every vector set | `pytest python/tests` |
| RTL, both architectures, every pipeline depth | Icarus Verilog on every streamed set; the synthesised netlists as well; lint without a warning | CI job `rtl`, `scripts/run_rtl.py`, `experiments/synthesis.py` |
| AXI4-Stream wrapper | packets, stalls on both sides, short packets, a reset inside a packet, protocol rules in every clock | CI jobs `rtl`, `integration` |
| On-chip self-test | signature equals the model; a forced fault is found; 90 to 97 % of all stuck-at faults | CI jobs `rtl`, `board`, `experiments/fault_coverage.py` |
| iCEBreaker bitstream | the logic decoded from the finished bitstream returns the signature in simulation | CI job `board` |
| Arty A7 design | the netlist of Artix-7 cells reports `PASS` over its serial port in simulation | CI job `board` |
| Animations and the page's player | drawn from a trace that is compared with every register of the cycle-accurate models at every clock | `pytest python/tests`, CI job `artifact` |
| HLS | C simulation of every set with the stand-in and the official `ap_int` headers | CI job `hls-csim` |
| MATLAB | `run_tests` under Octave | CI job `octave` |
| ONNX graphs | every set word for word in ONNX Runtime | CI job `models` |
| Results page | a JavaScript model written for the page replays every set in the browser | CI job `artifact` |

Faults injected into the models (a wrong constant, a cheaper rounding rule, a wrong delay-line tap, a swapped output) must make vector
sets fail; they do. A unit test fails when the RTL has changed since an experiment ran.

## Model files: ONNX and HDF5

Every processor is also a pair of files in [`models/`](models) ([index](models/README.md), [documentation](docs/models.md)): **12 ONNX
graphs** (opset 18), bit-accurate, with the word length as an input, and **4 HDF5 files** with the transforms, the architecture, the
measurements, the vectors and the graphs.

```python
import numpy as np, onnxruntime as ort
proc = ort.InferenceSession("models/onnx/pdct8_paper.onnx")
x = np.loadtxt("vectors/p8_paper_w12_in.txt", dtype=np.int32, ndmin=2)
X, X_dct = proc.run(None, {"x": x, "W": np.array(12, dtype=np.int64)})   # X = vectors/p8_paper_w12_out.txt
```

<details>
<summary>What is inside the graphs</summary>

![Interface of the graphs and the rounding functions](figures/onnx_functions.png)

(a) W sets only the input alignment and the output scale; the arithmetic between is the same for every W. (b)–(d) The rounding rules
as ONNX local functions, node by node.

![The ONNX graph of the 8-point processor](figures/onnx_graph_dct8.png)

Every node of the 8-point graph, grouped by its place in the architecture.

![Nodes of the 16-point graph by scope](figures/onnx_scopes.png)

Box width = nodes; levels = the even 8-point part, the rotations O1 … O4, the √2/2 scalings and the alignment.

![Effective transforms from the graphs](figures/effective_transform.png)

Every rounding replaced by the exact scaling gives the linear map the constants realise; its SQNR limit equals the SQNR measured at
W = 24 within 0.02 dB.

![How the model files are made and checked](figures/model_files.png)

</details>

## Repository layout

```
rtl/              Verilog: pdct8_core (8 points), pdct8_2d (8 x 8), pdct8_selftest, axis/pdct_axis (AXI4-Stream)
examples/         how to use the core: AXI4-Stream, FuseSoC, cocotb, iCEBreaker and Arty A7 boards
demo/             eight self-checking demos
notebooks/        quick tour for Colab
experiments/      area, clock, energy, exhaustive and random tests, BSD-100, JPEG, ECG, with their results
python/pdct/      bit-accurate and cycle-accurate models, constants, code generation, vectors, evidence
python/pdct_apps/ trace of every word, JPEG encoder, published transforms, rate-distortion and sensor tools
python/tests/     unit tests
sim/              self-checking test benches (Icarus Verilog, Verilator)
hls/              Vitis HLS kernels, C test benches, run_hls.tcl
matlab/           bit-accurate MATLAB / Octave functions and run_tests
vectors/          golden vectors and manifest
models/           ONNX graphs and HDF5 files of every processor
artifact/         results page (index.html), its sources, data and self-check
animations/       the processor at work: four animations as SVG, MP4 and GIF, with an index
figures/          the still figures, with an index
docs/             the chapters, with an index: clock by clock, implementation, FPGA, evaluation, results, model files
scripts/          builders, runners, smoke test, Vivado flow
```

## Contributing

Questions, board reports, ports and pull requests are welcome: [`CONTRIBUTING.md`](CONTRIBUTING.md) lists good places to start, from a
ten-minute test on a board to an inverse DCT. If the core or its models are useful to you, a star helps others to find them.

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
