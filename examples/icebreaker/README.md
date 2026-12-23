# Self-test on the iCEBreaker

The processor sends itself 512 frames, three times a second, and compares a CRC-32 of all 4,096 output
words with the signature of the bit-accurate model. Green LED: every word was right. Red LED: a run
failed. The UART (115200 baud) prints one line per run:

```
PDCT BF040433 PASS
```

```bash
sudo apt install yosys nextpnr-ice40 fpga-icestorm iverilog
make            # bitstream: 1,025 of 5,280 logic cells, 33 MHz (the board runs at 12 MHz)
make sim        # the design in simulation, with and without an injected fault
make bitsim     # the same test on the logic decoded from the finished bitstream
make prog       # load it into the board
```

`make bitsim` turns the bitstream back into Verilog with `icebox_vlog` and simulates that, so what is
tested is what the FPGA would be configured with. The bitstream has not been run on a physical board
yet: if you do, please [tell us what the LED said](https://github.com/VKHS/Novel-low-power-pipelined-DCT-processor-for-real-time-IoT-applications/issues/new?template=board.yml).

Another board needs a clock, two LEDs and a UART pin: change `icebreaker.pcf` and the parameter
`CLK_HZ` of `top.v`. Reports and pin files for other boards are welcome.
