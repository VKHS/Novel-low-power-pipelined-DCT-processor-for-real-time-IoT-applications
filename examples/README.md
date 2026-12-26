# Using the processor in your own design

| You want | Take |
|---|---|
| a block with AXI4-Stream ports (Vivado, LiteX, any SoC) | [`rtl/axis/pdct_axis.v`](../rtl/axis/pdct_axis.v), see below |
| the bare core with a clock enable | [`rtl/pdct8_core.v`](../rtl/pdct8_core.v) (8 points), [`rtl/pdct8_2d.v`](../rtl/pdct8_2d.v) (8 × 8 blocks) |
| to see it run on a board | [`icebreaker/`](icebreaker): self-test with LEDs and UART, open tools only; [`arty_a7/`](arty_a7): the same on an Artix-7, the FPGA family of the paper |
| constraints, clock limits and the area on an Artix-7 | [`docs/fpga.md`](../docs/fpga.md#8-build-it) |
| tests written in Python | [`cocotb/`](cocotb): the Verilog against the bit-accurate model, with random stalls |
| a dependency of a FuseSoC project | `vkhs:dsp:pdct`, see below |
| C++ for Vitis HLS | [`hls/`](../hls) |
| the arithmetic without hardware | `pip install "git+https://github.com/VKHS/Novel-low-power-pipelined-DCT-processor-for-real-time-IoT-applications.git#subdirectory=python"`, or the [ONNX graphs](../models) |

## AXI4-Stream

Add `rtl/*.v` and `rtl/axis/pdct_axis.v` to your project. Verilog-2005, no vendor primitives, no
include files, no generated IP.

```verilog
pdct_axis #(
    .TWOD(1),              // 8 x 8 blocks (0: frames of 8 samples)
    .W(12),                // word length, 8 ... 16
    .UNSIGNED(1),          // pixels 0 ... 255: subtract 128
    .PIPE(4)               // extra register levels for a higher clock, 0 ... 4
) u_dct (
    .aclk(clk), .aresetn(rst_n),
    .s_axis_tdata(pixel),  .s_axis_tvalid(pixel_valid), .s_axis_tready(pixel_ready), .s_axis_tlast(last_pixel),
    .m_axis_tdata(coef),   .m_axis_tvalid(coef_valid),  .m_axis_tready(coef_ready),  .m_axis_tlast(last_coef),
    .m_axis_tuser(place)   // {v, u}: column and row of the coefficient
);
```

* Pixels enter block by block, each block in raster order. Coefficients leave column by column, one
  per clock, the first one 104 + 2 · `PIPE` clocks after the first pixel (8 points: 20 + `PIPE`).
* `coef` is the orthonormal DCT divided by 2 with W − 10 fraction bits (8 points: divided by √2 with
  W − 9 fraction bits), sign-extended to whole bytes.
* `last_pixel` ends a packet of any number of blocks. The wrapper pushes the last coefficients out by
  itself; packets may follow each other without a gap.

## FuseSoC

```bash
fusesoc library add pdct https://github.com/VKHS/Novel-low-power-pipelined-DCT-processor-for-real-time-IoT-applications
fusesoc run --target=sim vkhs:dsp:pdct          # self-test in Icarus Verilog
fusesoc run --target=lint vkhs:dsp:pdct --TWOD 1 --W 16
fusesoc run --target=icebreaker vkhs:dsp:pdct   # bitstream
```

In your own `.core` file: `depend: ["vkhs:dsp:pdct"]`.

## Changing the design

| Change | Where |
|---|---|
| word length, constants, architecture, pipeline depth | parameters `W`, `MODE`, `ARCH`, `PIPE` |
| your own rotation constants | `MODES` in `python/pdct/rotator.py` and a chain in `python/pdct/folded.py`; `prove` tells whether both agree, `python -m pdct emit` writes the Verilog, HLS and MATLAB files, `python -m pdct vectors` new golden vectors |
| another input width | `B_IN`, `F_IN` of `pdct8_core` |
| another board | `icebreaker/top.v` needs a clock, two LEDs and a UART pin; `arty_a7/top_arty.v` shows how small the wrapper for a new board is |

`bash scripts/smoke_test.sh` tells whether everything still fits together.
