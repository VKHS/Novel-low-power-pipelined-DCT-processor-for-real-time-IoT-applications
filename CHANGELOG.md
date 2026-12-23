# Changes

## 2.0.0 (2026-12-23)

**Smaller and faster RTL**

* Compact architecture (`ARCH = 1`, now the default): 225 LUT and 336 FF at W = 8 instead of 920 and 401, the same
  words on the same clocks. The pipeline as drawn in Fig. 5 of the paper stays available as `ARCH = 0`.
* `PIPE = 0 … 4`: extra register levels, 180 to 284 MHz on an Artix-7.
* AXI4-Stream wrapper `rtl/axis/pdct_axis.v` for the 8-point and the 8 × 8 processor.
* `pdct8_selftest`: on-chip self-test with one signature per word length and constant set.
* Fixed: input alignment of `pdct8_core` at W = 8 in synthesis tools that treat an overridden parameter as unsigned. Simulation was right,
  Yosys built the wrong shift; the fault simulation of the netlist found it.

**Evaluation**

* `experiments/`: area, clock (Artix-7, iCE40, ECP5), standard cells with energy, exhaustive and random simulation, whole photographs,
  stuck-at faults, BSD-100, JPEG rate-distortion, transform quality, ECG. Results in `docs/evaluation.md`.
* `demo/`: eight self-checking demos.
* Smoke test with a quick mode; strict lint of 40 configurations.

**Use and reuse**

* `examples/`: AXI4-Stream guide, cocotb test bench, iCEBreaker board example with open tools; FuseSoC description `pdct.core`.
* `notebooks/quick_tour.ipynb`, a development container, contribution guide and issue forms.

## 1.0.0 (2026-12-04)

* Bit-accurate and cycle-accurate Python models of the 8-point, 16-point and 8 × 8 processors, Verilog, Vitis HLS C++, MATLAB, golden vectors,
  ONNX and HDF5 files, results page.
