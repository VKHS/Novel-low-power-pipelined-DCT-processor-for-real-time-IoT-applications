// ============================================================================
// Stage 2 (Fig. 5, STAGE 2): safe-scaling unit (/2, von Neumann rounding) and
// a single-delay-feedback butterfly with a four-register feedback line.
// Input order  x'1 x'2 x'3 x'4 | x'5 x'6 x'0 x'7 (pairs four clocks apart)
//   phases 0-3: the scaled input enters the line; the line output (the
//               differences of the previous frame and x''7) goes out
//   phases 4-6: sum out, difference into the line
//   phase 7   : x'4 and x'7 pass (x'4 out, x'7 into the line)
// Output order x''1 x''2 x''0 x''4 x''5 x''6 x''3 x''7 with
//   x''1 = x'1 + x'5  x''5 = x'1 - x'5   x''2 = x'2 + x'6  x''6 = x'2 - x'6
//   x''0 = x'3 + x'0  x''3 = x'3 - x'0   x''4 = x'4        x''7 = x'7
// (every x' halved first).  Controller reset value 5: phase 0 is the third
// enabled clock after x0 enters stage 1.
// ============================================================================
module pdct8_stage2 #(
    parameter W = 12
) (
    input  wire                clk,
    input  wire                rst,
    input  wire                en,
    input  wire signed [W-1:0] x,
    output reg  signed [W-1:0] y
);
    reg [2:0] ph;
    reg signed [W-1:0] f4 [0:3];

    // safe scaling: x/2 with the discarded bit OR-ed into the LSB (no adder)
    wire signed [W-1:0] xs   = {x[W-1], x[W-1:2], x[1] | x[0]};
    wire signed [W-1:0] a    = f4[3];
    wire                thru = (ph[2] == 1'b0) || (ph == 3'd7);

    integer i;
    always @(posedge clk) begin
        if (rst) begin
            ph <= 3'd5;
            y  <= 0;
            for (i = 0; i < 4; i = i + 1) f4[i] <= 0;
        end else if (en) begin
            ph <= ph + 3'd1;
            f4[0] <= thru ? xs : (a - xs);
            for (i = 1; i < 4; i = i + 1) f4[i] <= f4[i - 1];
            y <= thru ? a : (a + xs);
        end
    end
endmodule
