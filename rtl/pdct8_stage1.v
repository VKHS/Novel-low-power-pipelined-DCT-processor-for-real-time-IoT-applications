// ============================================================================
// Stage 1 of the pipelined 8-point DCT (Fig. 5, STAGE 1): double-line delay
// feedback butterfly on the in-order input stream x0 x1 ... x7.
//   top line    L7: seven registers; x0 leaves it when x7 arrives
//   bottom line R1: x1, x3, x5 wait one clock for x2, x4, x6; the difference
//               of each pair is written back and leaves one clock later
//   R2          holds x0 + x7 for one clock (the output slot is taken)
// Output order (one word per clock): x'1 x'2 x'3 x'4 x'5 x'6 x'0 x'7, where
//   x'0 = x0 + x7  x'1 = x1 + x2  x'3 = x3 + x4  x'5 = x5 + x6
//   x'7 = x0 - x7  x'2 = x1 - x2  x'4 = x3 - x4  x'6 = x5 - x6
// The stage controller is a 3-bit counter; every register advances only when
// en = 1 (the global clock enable of the pipeline).
// ============================================================================
module pdct8_stage1 #(
    parameter W = 12
) (
    input  wire                clk,
    input  wire                rst,
    input  wire                en,
    input  wire signed [W-1:0] x,
    output reg  signed [W-1:0] y
);
    reg [2:0] ph;                       // stage-1 controller: phase n of the input frame
    reg signed [W-1:0] l7 [0:6];        // top line
    reg signed [W-1:0] r1, r2;          // bottom line, x0 + x7

    wire signed [W-1:0] a   = (ph == 3'd7) ? l7[6] : r1;   // earlier operand
    wire signed [W-1:0] sum = a + x;
    wire signed [W-1:0] dif = a - x;

    integer i;
    always @(posedge clk) begin
        if (rst) begin
            ph <= 3'd0;
            r1 <= 0;
            r2 <= 0;
            y  <= 0;
            for (i = 0; i < 7; i = i + 1) l7[i] <= 0;
        end else if (en) begin
            ph <= ph + 3'd1;
            l7[0] <= x;
            for (i = 1; i < 7; i = i + 1) l7[i] <= l7[i - 1];
            case (ph)
                3'd0:                y <= r2;      // x'0 of the previous frame
                3'd2, 3'd4, 3'd6:    y <= sum;     // x'1, x'3, x'5
                default:             y <= r1;      // x'7 (prev), x'2, x'4, x'6
            endcase
            case (ph)
                3'd0:                r1 <= r1;     // keeps x0 - x7 one more clock
                3'd1, 3'd3, 3'd5:    r1 <= x;      // x1, x3, x5 wait
                default:             r1 <= dif;    // x1-x2, x3-x4, x5-x6, x0-x7
            endcase
            if (ph == 3'd7) r2 <= sum;             // x0 + x7
        end
    end
endmodule
