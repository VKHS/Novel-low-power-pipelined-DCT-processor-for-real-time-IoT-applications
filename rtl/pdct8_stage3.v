// ============================================================================
// Stage 3 (Fig. 5, STAGE 3): safe-scaling unit (/2; x''4 and x''7 are
// multiplied by sqrt(2)/2 instead, Section 2 of the paper) and a butterfly
// with a two-register feedback line and two hold registers.
// Input order  x''1 x''2 x''0 x''4 x''5 x''6 x''3 x''7
//   phase 2: (x''1, x''0) -> x'''0 out, x'''1 = x''0 - x''1 into Q1
//   phase 3: (x''2, x''4) -> x'''2 out, x'''4 = x''4 - x''2 into Q2
//   phase 4: x'''1 out, x''5 into Q1      phases 5, 6: x''6, x''3 pass
//   phase 7: (x''5, x''7) -> x'''5 out, x'''7 = x''7 - x''5 into Q1
//   phases 0, 1 (next frame): x'''4, x'''7 out
// Output order x'''0 x'''2 x'''1 x'''6 x'''3 x'''5 x'''4 x'''7.
// ============================================================================
module pdct8_stage3 #(
    parameter W    = 12,
    parameter MODE = 0
) (
    input  wire                clk,
    input  wire                rst,
    input  wire                en,
    input  wire signed [W-1:0] x,
    output reg  signed [W-1:0] y
);
    reg [2:0] ph;
    reg signed [W-1:0] l2 [0:1];
    reg signed [W-1:0] q1, q2;

    wire signed [W-1:0] xh = {x[W-1], x[W-1:2], x[1] | x[0]};     // /2, von Neumann
    wire signed [W-1:0] xr;                                         // * sqrt(2)/2
    pdct_ss2 #(.W(W), .MODE(MODE)) u_ss2 (.z(x), .y(xr));
    wire signed [W-1:0] xs  = (ph == 3'd3 || ph == 3'd7) ? xr : xh;
    wire signed [W-1:0] a   = (ph == 3'd7) ? q1 : l2[1];            // earlier operand
    wire signed [W-1:0] sum = a + xs;
    wire signed [W-1:0] dif = xs - a;                               // later - earlier

    always @(posedge clk) begin
        if (rst) begin
            ph <= 3'd0;
            l2[0] <= 0; l2[1] <= 0;
            q1 <= 0; q2 <= 0; y <= 0;
        end else if (en) begin
            ph <= ph + 3'd1;
            l2[0] <= xs;
            l2[1] <= l2[0];
            case (ph)
                3'd0:              y <= q2;     // x'''4 (previous frame)
                3'd1, 3'd4:        y <= q1;     // x'''7 (previous frame), x'''1
                3'd5, 3'd6:        y <= xs;     // x'''6, x'''3
                default:           y <= sum;    // x'''0, x'''2, x'''5
            endcase
            case (ph)
                3'd2, 3'd7:        q1 <= dif;   // x'''1, x'''7
                3'd4:              q1 <= xs;    // x''5 waits for x''7
                default:           q1 <= q1;
            endcase
            if (ph == 3'd3) q2 <= dif;          // x'''4
        end
    end
endmodule
