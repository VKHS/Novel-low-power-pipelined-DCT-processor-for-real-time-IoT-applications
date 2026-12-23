#!/usr/bin/env python3
"""From the Verilog to a JPEG file: the RTL computes every coefficient of a photograph.

The pixels go through ``pdct8_2d`` in simulation (Verilator, or Icarus Verilog if Verilator is not
installed), one per clock; the words that the RTL returns are quantised and Huffman-coded.

    python3 demo/04_rtl_to_jpeg.py
"""
import shutil
import subprocess

import numpy as np
from PIL import Image

from demo_tools import ROOT, Demo, skip

from pdct import dct2d, images
from pdct_apps import jpeg

W = 12
d = Demo(__doc__)
img = np.asarray(images.load("camera"))
blocks = jpeg.plane_blocks(img)


def icarus(blocks: np.ndarray) -> np.ndarray:
    b = ROOT / "build" / "demo"
    b.mkdir(parents=True, exist_ok=True)
    px = blocks.reshape(-1)
    (b / "px.hex").write_text("\n".join(f"{int(v) & 255:02x}" for v in px) + "\n")
    (b / "tb.v").write_text(f"""`timescale 1ns/1ps
module tb; reg clk = 0, rst = 1, v = 0; reg signed [7:0] x = 0, m [0:{px.size - 1}]; wire ov; wire signed [{W - 1}:0] y; integer i, f;
  pdct8_2d #(.W({W})) dut (.clk(clk), .rst(rst), .in_valid(v), .in_data(x), .out_valid(ov), .out_data(y));
  always #5 clk = ~clk;
  always @(posedge clk) if (ov) $fdisplay(f, "%0d", y);
  initial begin f = $fopen("out.txt"); $readmemh("px.hex", m); repeat (3) @(negedge clk); rst = 0; v = 1;
    for (i = 0; i < {px.size + 103}; i = i + 1) begin x = (i < {px.size}) ? m[i] : 8'd0; @(negedge clk); end
    $fclose(f); $finish; end
endmodule\n""")
    subprocess.run(["iverilog", "-g2005", "-o", "tb.vvp", "tb.v", *map(str, sorted((ROOT / "rtl").glob("*.v")))], cwd=b, check=True)
    subprocess.run(["vvp", "-n", "tb.vvp"], cwd=b, check=True, capture_output=True)
    c = np.loadtxt(b / "out.txt", dtype=np.int64).reshape(*blocks.shape[:2], 8, 8)
    return np.swapaxes(c, -1, -2)


if shutil.which("verilator"):
    from rtl_photos import through_rtl
    words, clocks, first = through_rtl(img, W, 0)
    print(f"Verilator: {img.shape[1]} x {img.shape[0]} pixels in {clocks:,} clocks, first coefficient after {first}")
elif shutil.which("iverilog"):
    crop = img[128:384, 128:384]
    img, blocks = crop, jpeg.plane_blocks(crop)
    words = icarus(blocks)
    print("Icarus Verilog, 256 x 256 crop")
else:
    skip("neither Verilator nor Icarus Verilog is installed")

model = dct2d.dct2d_fixed(blocks, W, "paper", 8)
d.check(f"all {words.size:,} coefficients equal the bit-accurate model", np.array_equal(words, model))
coef = words * dct2d.coef_scale(8, W)
path = d.out / "camera_rtl_q80.jpg"
path.write_bytes(jpeg.encode(img, 80, planes_dct=[coef]))
back = np.asarray(Image.open(path))
ps, ref = dct2d.psnr(img, back), len(jpeg.encode(img, 80))
print(f"JPEG quality 80: PSNR {ps:.2f} dB, {path.stat().st_size:,} bytes (double-precision DCT: {ref:,})")
d.wrote(path)
d.check("the file decodes with more than 35 dB", ps > 35)
d.check("the file is no more than 1 % longer than with a double-precision DCT", path.stat().st_size < 1.01 * ref)
d.finish()
