// Tops for the exhaustive check of the rotation units (experiments/rtl_exhaustive.py).

// Folded unit with its control store.  The operands of output (c - 4) mod 8 are applied in phase c.
module rot_folded #(
    parameter W    = 8,
    parameter MODE = 0,
    parameter PIPE = 0
) (
    input  wire                clk,
    input  wire                rst,
    input  wire signed [W-1:0] a,
    input  wire signed [W-1:0] b,
    output wire [2:0]          c,
    output wire signed [W-1:0] y
);
    wire full, n7, n0, n23, n14, q1w, scale, fly, ax, k1, lnw, ng;
    wire [1:0] bs;
    wire [8:0] sg;
    pdct8c_ctrl #(.MODE(MODE), .PIPE(PIPE)) u_ctrl (
        .clk(clk), .rst(rst), .en(1'b1), .c(c), .full(full), .n7(n7), .n0(n0), .n23(n23), .n14(n14),
        .q1w(q1w), .scale(scale), .fly(fly), .ax(ax), .k1(k1), .lnw(lnw), .bs(bs), .sg(sg), .ng(ng));
    pdct_rotf #(.W(W), .MODE(MODE), .PIPE(PIPE)) u_rot (
        .clk(clk), .rst(rst), .en(1'b1), .a(a), .b(b), .k({k1, c[0]}), .sg(sg), .ng(ng), .y(y));
endmodule

// Unit of Fig. 5: both outputs of one rotation at once.
module rot_fig5 #(
    parameter W    = 8,
    parameter MODE = 0
) (
    input  wire                clk,
    input  wire                rst,
    input  wire [1:0]          k,
    input  wire signed [W-1:0] re,
    input  wire signed [W-1:0] im,
    output wire signed [W-1:0] x_re,
    output wire signed [W-1:0] x_im
);
    pdct_rot #(.W(W), .MODE(MODE)) u_rot (.clk(clk), .rst(rst), .en(1'b1), .start(1'b1), .k(k),
                                          .re(re), .im(im), .x_re(x_re), .x_im(x_im));
endmodule
