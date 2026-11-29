// ============================================================================
// Stage 4 (Fig. 5, STAGE 4): the unified rotation unit (COR.1, COR.2, COR.3
// sharing one RSU / rotation / RSD datapath, pdct_rot) and the delay lines
// that put the outputs into natural order.
// Input order  x'''0 x'''2 x'''1 x'''6 x'''3 x'''5 x'''4 x'''7
//   DL: nine-register line on the input; taps 1, 4, 7, 9 clocks
//   phase 4: COR.2 on (x'''3, x'''6)   -> X2, X6
//   phase 5: COR.1 on (x'''5, x'''2)   -> X1, X7
//   phase 7: COR.3 on (x'''7, x'''4)   -> X3, X5
//   x'''0 and x'''1 bypass the unit (X0, X4) through the DL line
//   RE (2 registers) and IM (6 registers) delay the unit's outputs
// Output order X0 X1 X2 X3 X4 X5 X6 X7.  Controller reset value 5.
// ============================================================================
module pdct8_stage4 #(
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
    reg signed [W-1:0] dl [0:8];
    reg signed [W-1:0] re [0:1];
    reg signed [W-1:0] im [0:5];

    wire        start = (ph == 3'd4) || (ph == 3'd5) || (ph == 3'd7);
    wire [1:0]  k     = (ph == 3'd5) ? 2'd1 : ((ph == 3'd4) ? 2'd2 : 2'd3);
    wire signed [W-1:0] im_in = (ph == 3'd5) ? dl[3] : dl[0];
    wire signed [W-1:0] pc_re, pc_im;

    pdct_rot #(.W(W), .MODE(MODE)) u_rot (
        .clk(clk), .rst(rst), .en(en), .start(start), .k(k),
        .re(x), .im(im_in), .x_re(pc_re), .x_im(pc_im));

    integer i;
    always @(posedge clk) begin
        if (rst) begin
            ph <= 3'd5;
            y  <= 0;
            for (i = 0; i < 9; i = i + 1) dl[i] <= 0;
            re[0] <= 0; re[1] <= 0;
            for (i = 0; i < 6; i = i + 1) im[i] <= 0;
        end else if (en) begin
            ph <= ph + 3'd1;
            dl[0] <= x;
            for (i = 1; i < 9; i = i + 1) dl[i] <= dl[i - 1];
            re[0] <= pc_re;
            re[1] <= re[0];
            im[0] <= pc_im;
            for (i = 1; i < 6; i = i + 1) im[i] <= im[i - 1];
            case (ph)
                3'd7:        y <= dl[6];    // X0 (x'''0, seven clocks)
                3'd0, 3'd2:  y <= pc_re;    // X1 (COR.1), X3 (COR.3)
                3'd1:        y <= re[1];    // X2 (COR.2)
                3'd3:        y <= dl[8];    // X4 (x'''1, nine clocks)
                3'd4:        y <= pc_im;    // X5 (COR.3)
                default:     y <= im[5];    // X6 (COR.2), X7 (COR.1)
            endcase
        end
    end
endmodule
