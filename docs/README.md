# Documentation

In this order the chapters lead from the idea to the numbers.

| | Chapter | What it answers |
|---:|---|---|
| 1 | [One frame, clock by clock](clock_by_clock.md) | Where is every interim word in every clock, which adder makes it, and why does it take 19 clocks? All registers as a file: [`clock_by_clock.csv`](clock_by_clock.csv) |
| 2 | [Implementation details](implementation.md) | Number formats, rounding, flow graph, constants, registers and control of both architectures |
| 3 | [The processor on the FPGA](fpga.md) | How much of the Artix-7 does it take, where does every cell sit, what limits the clock, how do I use it in my design? |
| 4 | [Evaluation](evaluation.md) | Area, clock and energy, tests of the RTL, BSD-100, JPEG, a sensor signal |
| 5 | [Results](results.md) | Every claim with its basis and the command that reproduces it; accuracy tables |
| 6 | [Model files](models.md) | The ONNX graphs and HDF5 files of every processor |

Pictures: [animations](../animations/README.md) and [figures](../figures/README.md). Guides: [use the core in your design](../examples/README.md),
[demos](../demo/README.md), [experiments](../experiments/README.md), [contribute](../CONTRIBUTING.md).

Chapters 1, 3, 4 and 5 are written by scripts from the models and the stored results: `make report`.
