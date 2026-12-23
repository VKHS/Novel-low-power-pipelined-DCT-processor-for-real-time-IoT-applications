#!/usr/bin/env python3
"""The on-chip self-test at work: a good core passes, a core with a stuck bit fails.

Runs the Verilog of ``pdct8_selftest`` in Icarus Verilog.

    python3 demo/08_self_test.py
"""
import shutil
import subprocess

from demo_tools import ROOT, Demo, skip

from pdct import bist

d = Demo(__doc__)
if shutil.which("iverilog") is None:
    skip("Icarus Verilog is not installed")
b = ROOT / "build" / "demo"
b.mkdir(parents=True, exist_ok=True)
TB = """`timescale 1ns/1ps
module tb; reg clk = 0, rst = 1, test = 0; wire busy, done, pass; wire [31:0] sig; integer n = 0;
  pdct8_selftest #(.W(8)) dut (.clk(clk), .rst(rst), .test(test), .busy(busy), .done(done), .pass(pass), .signature(sig),
                               .in_valid(1'b0), .in_data(8'd0));
  always #5 clk = ~clk;  always @(posedge clk) if (busy) n = n + 1;
  initial begin repeat (3) @(negedge clk); rst = 0; @(negedge clk) test = 1; @(negedge clk) test = 0; FAULT
    wait (done); @(negedge clk) $display("%0d %h %0d", pass, sig, n); $finish; end
endmodule
"""
want = bist.signature(8)
print(f"signature of the bit-accurate model, W = 8: {want:08x}\n")
P = "dut.u_core.g_compact.u_pipe."
for name, fault in (("good core", ""), ("stage-1 register R1, bit 3 stuck at 1", f"force {P}u_s1.r1[3] = 1'b1;"),
                    ("stage-2 output, lowest bit stuck at 0", f"force {P}s2[0] = 1'b0;"),
                    ("rounding increment stuck at 0", f"force {P}u_s4.u_rot.g_paper.ci = 1'b0;"),
                    ("operand select stuck at 0", f"force {P}ax = 1'b0;")):
    (b / "st.v").write_text(TB.replace("FAULT", fault))
    subprocess.run(["iverilog", "-g2005", "-s", "tb", "-o", "st.vvp", "st.v", *map(str, sorted((ROOT / "rtl").glob("*.v")))], cwd=b, check=True)
    r = subprocess.run(["vvp", "-n", "st.vvp"], cwd=b, check=True, capture_output=True, text=True).stdout.split()
    ok, sig, n = r[0] == "1", r[1], int(r[2])
    print(f"{name:40s} signature {sig}   {'pass' if ok else 'fail'}   ({n:,} clocks)")
    d.check(f"{name}: {'passes' if not fault else 'is found'}", ok == (not fault) and (int(sig, 16) == want) == (not fault))
d.finish()
