# Experiments

Scripts behind [`docs/evaluation.md`](../docs/evaluation.md). Each one writes `results/<name>.json`
with the versions of its tools and, when it depends on the Verilog, the digest of `rtl/*.v`; a unit
test fails when the RTL has changed since. `--quick` runs a short version and leaves the stored
results alone. A script whose tool or data set is missing says so and exits with status 77 (skipped).

```bash
python3 experiments/run_all.py --quick                 # short versions of all, about two minutes
python3 experiments/datasets.py                        # fetches the public data into data/ (about 80 MB)
python3 experiments/run_all.py                         # everything, about an hour on two cores
python3 experiments/run_all.py synthesis place_route   # some of them
python3 scripts/report_evaluation.py > docs/evaluation.md
python3 scripts/report_fpga.py > docs/fpga.md
```

| Script | Question | Needs |
|---|---|---|
| `rtl_exhaustive.py` | Do the folded rotation unit and the unit of Fig. 5 return the reference for **every** pair of operands? | Verilator, C++ compiler |
| `rtl_stress.py` | Do both architectures survive random frames, input pauses and resets at any moment? | Verilator, C++ compiler |
| `rtl_photos.py` | Do whole photographs come out of the 2-D RTL as the bit-accurate model says? | Verilator, C++ compiler |
| `fault_coverage.py` | How many stuck-at faults do the vector sets and the on-chip self-test find? | Yosys, C++ compiler |
| `synthesis.py` | LUTs and flip-flops of every configuration; do the netlists still return every vector? | Yosys, Icarus Verilog |
| `place_route.py` | Which clock after placement and routing (Artix-7, iCE40, ECP5)? | Yosys, nextpnr |
| `floorplan.py` | Where does every cell sit on the Artix-7, what limits the clock, which cells carry the data in each clock? ([`docs/fpga.md`](../docs/fpga.md)) | Yosys, Icarus Verilog, nextpnr for the Artix-7 and its database |
| `asic.py` | Area, clock and energy per sample in an open 130 nm standard-cell library | Yosys, Icarus Verilog, OpenSTA, sky130 library |
| `bsd100.py` | Tables 6 and 7 of the paper on its own data set | BSD-100 |
| `jpeg_rd.py` | What does the processor cost a JPEG encoder in bit rate? | Kodak pictures |
| `transforms.py` | Coding gain and error energy beside published multiplier-free transforms | – |
| `ecg.py` | What does the 1-D processor do to a medical sensor signal? | ECG record |

## Tools

Icarus Verilog, Verilator, Yosys and nextpnr for iCE40 and ECP5 are packages of Debian and Ubuntu
(`apt install iverilog verilator yosys nextpnr-ice40 nextpnr-ecp5`). Two are built from source:

**nextpnr for the Artix-7** (`place_route.py` and `floorplan.py`; the Artix-7 rows are skipped without it). Build
[nextpnr](https://github.com/YosysHQ/nextpnr) with the Himbaechel architecture, the `xilinx`
micro-architecture and the [Project X-Ray database](https://github.com/openXC7/prjxray-db) for the
`xc7a50t`, after

```bash
git checkout 08f929de7e5d41a6cf15a51280152d2934596e64
git apply path/to/this/repository/experiments/fpga/nextpnr_carry_bypass.patch
```

The slice of a 7-series device can feed the direct operand of a carry chain from its bypass pin
(AX … DX). Unpatched, nextpnr always takes the O5 output of the LUT, so an adder whose LUT needs
all six inputs gets a second LUT per bit; the patch lets it use the bypass pin, as Vivado does.
The patch changes two files of nextpnr and stands under the ISC license of that project.
Then `export NEXTPNR_HIMBAECHEL=/path/to/nextpnr-himbaechel PRJXRAY_DB=/path/to/prjxray-db`.

**OpenSTA and the sky130 library** (`asic.py`). Build [OpenSTA](https://github.com/The-OpenROAD-Project/OpenSTA)
and take `sky130_fd_sc_hd__tt_025C_1v80.lib` from
[OpenROAD-flow-scripts](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts)
(`flow/platforms/sky130hd/lib`). Then `export STA=/path/to/sta SKY130_LIB=/path/to/the.lib`.

## Data

`datasets.py` clones three public collections into `data/` (or `$PDCT_DATA`); nothing of them is
stored in this repository.

| Set | Used by | Terms |
|---|---|---|
| Berkeley Segmentation Data Set 500; its 100 `val` pictures are the BSD-100 set of the paper | `bsd100.py` | non-commercial research and education |
| Kodak Lossless True Color Image Suite, 24 pictures, 768 × 512 | `jpeg_rd.py` | understood to be released by Kodak for unrestricted use |
| [MIT-BIH Arrhythmia Database](https://doi.org/10.13026/C2F305) (G. Moody, R. Mark, PhysioNet), five minutes of record 208: the file of `scipy.datasets.electrocardiogram` | `ecg.py`, `demo/06_heartbeat.py` | Open Data Commons Attribution License v1.0 |

## Baseline

`baseline/dct8_evenodd.v` is a conventional design with the interface of `pdct8_core`: the
even–odd decomposition of the DCT matrix with four general multipliers, one sample per clock in,
one coefficient per clock out, constants of the same width as the data. It is synthesised once with
LUT multipliers and once with DSP slices. `baseline/model.py` is its bit-accurate model.

## Vivado

`scripts/vivado_synth.tcl` measures what these scripts cannot: utilisation, clock and power in the
tool and on the device of the paper. It writes `fpga_measured.json`; copied to `artifact/data/` and
followed by `python3 scripts/make_artifact.py`, it turns the red *pending* entries into numbers.

```bash
vivado -mode batch -source scripts/vivado_synth.tcl                                        # W = 8, PIPE = 0
vivado -mode batch -source scripts/vivado_synth.tcl -tclargs pdct8_core 8 0 3.333 1 4      # 300 MHz target, PIPE = 4
```
