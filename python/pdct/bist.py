"""On-chip self-test of the 8-point processor: stimulus, signature and rtl/pdct8_selftest.v.

Stimulus.  The PRBS-23 sequence of ITU-T O.150 (x^23 + x^18 + 1), eight bits per clock; the
register advances in every clock.  The core takes a sample unless bits 22:20 are all zero, so
the input pauses in about one clock of eight.  In every eighth frame a sample is replaced by
-128 or 127 (its sign bit decides), which drives the words to the ends of their range.

Signature.  A 32-bit register with the CRC-32 polynomial takes {out_index, out_data} of every
valid output word.  The words do not depend on the pauses, on ARCH or on PIPE, so there is one
signature per word length and constant set; ``signature`` computes it from the bit-accurate
model and ``verilog`` writes the table into the RTL.
"""
from __future__ import annotations

import numpy as np

from .core8 import Config, dct8_fixed

SEED = 0x2AAAAB & 0x7FFFFF
POLY = 0x04C11DB7
FRAMES = 512
WS = tuple(range(8, 17))


def prbs_step(s: int) -> int:
    """Eight steps of x^23 + x^18 + 1."""
    n = ((s >> 15) ^ (s >> 10)) & 0xFF
    return ((s << 8) | n) & 0x7FFFFF


def stimulus(frames: int = FRAMES):
    """(samples as a (frames, 8) array, number of clocks until the last one is taken)."""
    s, out, clocks = SEED, [], 0
    while len(out) < 8 * frames:
        clocks += 1
        if s >> 20:                                  # not paused
            v = s & 0xFF
            if (len(out) >> 3) & 7 == 7:
                v = 0x80 if v & 0x80 else 0x7F
            out.append(v - 256 if v & 0x80 else v)
        s = prbs_step(s)
    return np.array(out).reshape(-1, 8), clocks


def signature(w: int, mode: str = "paper", frames: int = FRAMES) -> int:
    x, _ = stimulus(frames)
    y = dct8_fixed(x, Config(w=w, mode=mode)).reshape(-1)
    sig = 0
    for i, v in enumerate(y):
        d = (i & 7) << w | (int(v) & ((1 << w) - 1))
        sig = ((sig << 1) & 0xFFFFFFFF) ^ (POLY if sig >> 31 else 0) ^ d
    return sig


def verilog(header: str) -> str:
    """rtl/pdct8_selftest.v"""
    _, clocks = stimulus()
    rows = []
    for m, mode in enumerate(("paper", "fine")):
        for w in WS:
            rows.append(f"            {{1'd{m}, 5'd{w}}}: expected = 32'h{signature(w, mode):08x};")
    return "\n".join([
        f"// {header}",
        "// ============================================================================",
        "// The 8-point processor with an on-chip self-test.",
        "//   test = 0   the ports behave like those of pdct8_core",
        "//   test = 1   (one clock is enough) starts the self-test: the core is reset and gets",
        f"//              {FRAMES} frames of the PRBS-23 sequence of ITU-T O.150 with pauses, every eighth",
        "//              frame at the ends of the input range; a 32-bit CRC register takes every",
        "//              output word.  busy falls and done rises after about",
        f"//              {clocks + 22:,} clocks; pass = 1 if the signature equals the one of the bit-accurate",
        "//              model (python/pdct/bist.py).  Then the core is reset again and the ports",
        "//              return to normal operation.",
        "// Measured stuck-at fault coverage: docs/evaluation.md.",
        "// ============================================================================",
        "module pdct8_selftest #(",
        "    parameter W    = 8,                             // 8 ... 16",
        "    parameter MODE = 0,",
        "    parameter ARCH = 1,",
        "    parameter PIPE = 0",
        ") (",
        "    input  wire                clk,",
        "    input  wire                rst,",
        "    input  wire                test,",
        "    output reg                 busy,",
        "    output reg                 done,",
        "    output reg                 pass,",
        "    output reg  [31:0]         signature,",
        "    input  wire                in_valid,",
        "    input  wire signed [7:0]   in_data,",
        "    output wire                out_valid,",
        "    output wire signed [W-1:0] out_data,",
        "    output wire [2:0]          out_index",
        ");",
        f"    localparam [22:0] SEED  = 23'h{SEED:06x};",
        f"    localparam        WORDS = {8 * FRAMES};",
        "    reg [31:0] expected;",
        "    wire [4:0] w_sel = W[4:0];",
        "    wire       m_sel = MODE[0];",
        "    always @(*)",
        "        case ({m_sel, w_sel})",
        *rows,
        "            default: expected = 32'h0;",
        "        endcase",
        "",
        "    // ---- stimulus",
        "    reg  [22:0] s;                                   // PRBS-23, eight steps per clock",
        "    reg  [5:0]  n;                                   // sample counter: frame number mod 8, sample",
        "    wire        go   = |s[22:20];                    // pause in one clock of eight",
        "    wire [7:0]  data = (n[5:3] == 3'd7) ? {s[7], {7{~s[7]}}} : s[7:0];",
        "",
        "    // ---- core",
        "    wire core_rst   = rst | (test & ~busy) | (busy & last);",
        "    wire core_valid = busy ? go : in_valid;",
        "    wire v;",
        "    assign out_valid = v & ~busy;",
        "    pdct8_core #(.W(W), .MODE(MODE), .ARCH(ARCH), .PIPE(PIPE)) u_core (",
        "        .clk(clk), .rst(core_rst), .in_valid(core_valid), .in_data(busy ? $signed(data) : in_data),",
        "        .out_valid(v), .out_data(out_data), .out_index(out_index));",
        "",
        "    // ---- signature and control",
        "    reg  [12:0] words;",
        "    wire        last = (words == WORDS);",
        "    wire [31:0] next = {signature[30:0], 1'b0} ^ (signature[31] ? 32'h04c11db7 : 32'h0)",
        "                       ^ {{(29-W){1'b0}}, out_index, out_data};",
        "    always @(posedge clk) begin",
        "        if (rst) begin",
        "            busy <= 1'b0; done <= 1'b0; pass <= 1'b0;",
        "            s <= SEED; n <= 6'd0; words <= 13'd0; signature <= 32'd0;",
        "        end else if (!busy) begin",
        "            if (test) begin",
        "                busy <= 1'b1; done <= 1'b0; pass <= 1'b0;",
        "                s <= SEED; n <= 6'd0; words <= 13'd0; signature <= 32'd0;",
        "            end",
        "        end else begin",
        f"            s <= {{s[14:0], s[22:15] ^ s[17:10]}};",
        "            if (go) n <= n + 6'd1;",
        "            if (last) begin",
        "                busy <= 1'b0; done <= 1'b1; pass <= (signature == expected);",
        "            end else if (v) begin",
        "                words <= words + 13'd1;",
        "                signature <= next;",
        "            end",
        "        end",
        "    end",
        "endmodule",
        ""])
