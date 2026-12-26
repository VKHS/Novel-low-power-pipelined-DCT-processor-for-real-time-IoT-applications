# Contributing

Questions, corrections, measurements and code are welcome. Open an
[issue](https://github.com/VKHS/Novel-low-power-pipelined-DCT-processor-for-real-time-IoT-applications/issues) to
ask or to announce something larger; small fixes can go straight into a pull request.

## Set up

```bash
git clone https://github.com/<you>/Novel-low-power-pipelined-DCT-processor-for-real-time-IoT-applications.git pdct
cd pdct
pip install -e "python[test,figures,models]"
sudo apt install iverilog verilator yosys        # optional; checks without their tool are skipped
bash scripts/smoke_test.sh quick                 # a few seconds
```

Without a local installation: *Code → Codespaces → Create codespace* opens an editor in which all of
this is installed (`.devcontainer/`).

## Good places to start

| Contribution | Size | Where |
|---|---|---|
| Run the self-test on an iCEBreaker and report what the LED says | 10 minutes | [`examples/icebreaker`](examples/icebreaker) |
| Run the self-test on an Arty A7-35T with Vivado and report what the LED says | 20 minutes | [`examples/arty_a7`](examples/arty_a7) |
| Vivado numbers for the XC7A25T of the paper: the red cells of [`docs/fpga.md`](docs/fpga.md) | an hour | [`scripts/vivado_synth.tcl`](scripts/vivado_synth.tcl) writes the file for the results page |
| Quartus or Radiant numbers for a device you have | an hour | `rtl/*.v` needs no change |
| Pin file for another board: ULX3S, PYNQ-Z2, Tang Nano, … | an hour | `examples/icebreaker/top.v` needs a clock, two LEDs and a UART pin; [`examples/arty_a7/top_arty.v`](examples/arty_a7/top_arty.v) is a wrapper to copy |
| A quantiser and a zig-zag buffer behind `pdct8_2d` | a few days | the JPEG tables and the bit-exact reference are in [`python/pdct_apps/jpeg.py`](python/pdct_apps/jpeg.py) |
| The inverse DCT in the same style (one shift-add chain, one output per clock) | a few days | [`python/pdct/folded.py`](python/pdct/folded.py) describes the forward chain and proves it exact |
| Placement and routing of the sky130 netlist with OpenROAD | a few days | [`experiments/asic.py`](experiments/asic.py) stops after synthesis |
| 16-point RTL | a week | [`python/pdct/core16.py`](python/pdct/core16.py) is the bit-accurate model, `vectors/` has the golden vectors |

## Before a pull request

* `bash scripts/smoke_test.sh` passes. It runs what CI runs, as far as the tools are installed.
* Generated files are generated: after a change in `python/pdct` run `python -m pdct emit`; after a change of
  arithmetic also `python -m pdct vectors`. A test fails when a committed file differs from a fresh run.
* A change of `rtl/*.v` makes the stored results of `experiments/` stale, and a test says so. Run the
  experiments whose tools you have, or say in the pull request that they are open.
* Numbers come from a script. Values that are quoted, estimated or not measured yet are marked as such.
* New RTL comes with a self-checking test bench in `sim/` and an entry in `scripts/run_rtl.py`.

Verilog is Verilog-2005 without vendor primitives; Python is 3.10 or later. Comments and documents say
what the code does, in short sentences.

By contributing you agree that your work is published under the [MIT license](LICENSE) of this repository.
Please be kind and stick to the subject; everyone started somewhere.
