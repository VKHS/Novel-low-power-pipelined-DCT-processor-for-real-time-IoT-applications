# Self-test on an Artix-7 board

The design of [`../icebreaker`](../icebreaker) on a Digilent Arty A7-35T. Its XC7A35T belongs to the family
of the XC7A25T of the paper and has the same slices. The processor (`PIPE = 4`) sends itself 512 frames,
three times a second, and compares a CRC-32 of all 4,096 output words with the signature of the
bit-accurate model. Green LED: every word was right. Red LED: a run failed. The USB serial port
(115200 baud) prints one line per run:

```
PDCT BF040433 PASS
```

```bash
make vivado     # Vivado: build/arty_a7/pdct.bit and the utilisation, timing and power reports
make            # Yosys and nextpnr-himbaechel: 430 LUT, 627 FF, 234 MHz (the board runs at 100 MHz)
make sim        # simulation of the Verilog
make netsim     # the same test on the netlist of Artix-7 cells
```

`make netsim` runs the netlist of LUTs, carry chains and flip-flops at the real clock and baud rate and
reads the line above from the serial output. The design has not been on a physical board yet: if you load
it, please [tell us what the LED said](https://github.com/VKHS/Novel-low-power-pipelined-DCT-processor-for-real-time-IoT-applications/issues/new?template=board.yml).
How to build nextpnr for the Artix-7: [`experiments/README.md`](../../experiments/README.md#tools).

For the Arty A7-100T: `vivado -mode batch -source build.tcl -tclargs xc7a100tcsg324-1`. Another Artix-7 board
needs other pins in `arty_a7.xdc` and its clock in the parameter `CLK_HZ`. The processor alone on the
XC7A25T: `scripts/vivado_synth.tcl`, [`docs/fpga.md`](../../docs/fpga.md).
