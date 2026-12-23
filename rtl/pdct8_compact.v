// ============================================================================
// Compact architecture of the pipelined 8-point DCT: the words and the clocks
// of the pipeline of Fig. 5 (pdct8_stage1 ... pdct8_stage4), one real output
// of the rotation unit per clock.  Register-level model: python/pdct/compact8.py.
//
//   * stage 4 computes X0 ... X7 one after the other on pdct_rotf, so there is
//     one shift-add path instead of a real and an imaginary one, and no
//     output delay lines;
//   * the stages subtract later - earlier: the arriving word is the direct
//     operand of the carry chain, the stored word comes from a multiplexer in
//     the same LUT.  Differences travel negated; the rounding stage of
//     pdct_rotf puts the signs back (ng);
//   * the sqrt(2)/2 product of stage 3 is finished by the adder of stage 2;
//   * one phase counter and one control store (pdct8c_ctrl) drive all stages.
//
// Phase c belongs to stages 2 and 4; stages 1 and 3 run three phases ahead
// (n = c + 3).  The control signals are described in pdct8c_ctrl.v.
// ============================================================================

// ---------------------------------------------------------------- stage 1
// In  x0 ... x7 (n = 0 ... 7); out x'1 -x'2 x'3 -x'4 x'5 -x'6 x'0 -x'7.
module pdct8c_stage1 #(
    parameter W = 12
) (
    input  wire                clk,
    input  wire                rst,
    input  wire                en,
    input  wire                n7,                          // x7 arrives: pair (x0, x7)
    input  wire                n0,                          // R2 goes out, R1 waits
    input  wire                odd,                         // c[0]; n = 2, 4, 6: sums go out
    input  wire signed [W-1:0] x,
    output reg  signed [W-1:0] y
);
    reg signed [W-1:0] l7 [0:6];
    reg signed [W-1:0] r1, r2;
    wire signed [W-1:0] a   = n7 ? l7[6] : l7[0];           // earlier operand
    wire signed [W-1:0] sum;
    wire signed [W-1:0] dif = x - a;                        // later - earlier
    pdct_add #(.N(W)) u_sum (.d(x), .e(a), .c(1'b0), .s(sum));
    integer i;
    always @(posedge clk) begin
        if (rst) begin
            for (i = 0; i < 7; i = i + 1) l7[i] <= 0;
            r1 <= 0; r2 <= 0; y <= 0;
        end else if (en) begin
            l7[0] <= x;
            for (i = 1; i < 7; i = i + 1) l7[i] <= l7[i - 1];
            r2 <= sum;                                      // read at n = 0: x0 + x7
            if (!n0) r1 <= dif;                             // x7 - x0 waits one clock more
            y <= n0 ? r2 : (odd ? sum : r1);
        end
    end
endmodule

// ---------------------------------------------------------------- stage 2
// In  x'1 x'2 x'3 x'4 x'5 x'6 x'0 x'7 (c = 0 ... 7); out x''1 x''2 x''0 x''4 | x''5
// x''6 x''3 x''7, already scaled for stage 3: / 2, and x''4, x''7 times sqrt(2)/2 as
// (z + r z / 2^S) / 2 with r z / 2^S formed one clock earlier (register h).
module pdct8c_stage2 #(
    parameter W    = 12,
    parameter MODE = 0
) (
    input  wire                clk,
    input  wire                rst,
    input  wire                en,
    input  wire                scale,                       // x''7, x''4: finish the product
    input  wire                fly,                         // butterfly (pairs four apart)
    input  wire signed [W-1:0] x,
    output reg  signed [W-1:0] y
);
    localparam S = (MODE == 0) ? 3 : 13;
    reg signed [W-1:0] f4 [0:3];
    reg signed [W-3:0] h;
    wire signed [W-1:0] xs = {x[W-1], x[W-1:2], x[1] | x[0]};   // / 2, von Neumann rounding
    wire signed [W-1:0] a  = f4[3];
    // r z, exact; z = x'4 or x'7 is a halved difference and uses W - 1 bits
    wire signed [W+S-3:0] rz;
    wire                  part;                                  // r z / 2^S has a fraction
    generate if (MODE == 0) begin : g_paper                      // 0.1011_2 = (1 + 3/8) / 2
        wire signed [W-2:0] z = f4[2][W-2:0];
        assign rz   = z + $signed({z, 1'b0});
        assign part = a[2] | a[1] | a[0];
    end else begin : g_fine                                      // 11585/2^14 = (1 + 3393/2^13) / 2
        wire signed [W+S-3:0] z  = $signed(f4[2]);
        wire signed [W+S-3:0] ax = a;
        assign rz   = (z <<< 12) - (z <<< 10) + (z <<< 8) + (z <<< 6) + z;
        assign part = |ax[S-1:0];
    end endgenerate
    // butterfly sum, product or the line output; sticky rounds the product to odd
    wire                sticky = scale & part;
    wire signed [W-1:0] e = scale ? {{2{h[W-3]}}, h} : (fly ? xs : {W{1'b0}});
    wire signed [W-1:0] s;
    wire signed [W-1:0] g = fly ? a : {W{1'b0}};
    pdct_add #(.N(W)) u_sum (.d(a), .e(e), .c(sticky), .s(s));
    integer i;
    always @(posedge clk) begin
        if (rst) begin
            for (i = 0; i < 4; i = i + 1) f4[i] <= 0;
            h <= 0; y <= 0;
        end else if (en) begin
            f4[0] <= xs - g;                                     // later - earlier, or the input
            for (i = 1; i < 4; i = i + 1) f4[i] <= f4[i - 1];
            h <= rz[W+S-3:S];
            y <= {s[W-1], s[W-1:2], s[1] | (s[0] & ~sticky)};    // / 2, von Neumann rounding
        end
    end
endmodule

// ---------------------------------------------------------------- stage 3
// In  x''1 x''2 x''0 x''4 x''5 x''6 x''3 x''7 (n = 0 ... 7), scaled;
// out x'''0 x'''2 x'''1 x'''6 x'''3 x'''5 x'''4 x'''7 (2, 3, 4, 5, 7 negated).
module pdct8c_stage3 #(
    parameter W = 12
) (
    input  wire                clk,
    input  wire                rst,
    input  wire                en,
    input  wire                n7,                          // pair (x''5, x''7)
    input  wire                n23,                         // pairs (x''1, x''0), (x''2, x''4)
    input  wire                n0,                          // Q2 goes out
    input  wire                n14,                         // Q1 goes out
    input  wire                q1w,                         // Q1 <- x'''1, x''5, x'''7
    input  wire signed [W-1:0] x,
    output reg  signed [W-1:0] y
);
    reg signed [W-1:0] l2 [0:1];
    reg signed [W-1:0] q1, q2;
    wire signed [W-1:0] a   = n7 ? q1 : (n23 ? l2[1] : {W{1'b0}});
    wire signed [W-1:0] sum;
    wire signed [W-1:0] dif = x - a;
    pdct_add #(.N(W)) u_sum (.d(x), .e(a), .c(1'b0), .s(sum));
    always @(posedge clk) begin
        if (rst) begin
            l2[0] <= 0; l2[1] <= 0; q1 <= 0; q2 <= 0; y <= 0;
        end else if (en) begin
            l2[0] <= x;
            l2[1] <= l2[0];
            if (q1w) q1 <= dif;
            if (n23) q2 <= dif;                             // second load: x'''4
            y <= n0 ? q2 : (n14 ? q1 : sum);
        end
    end
endmodule

// ---------------------------------------------------------------- stage 4
// In  x'''0 x'''2 x'''1 x'''6 x'''3 x'''5 x'''4 x'''7 (c = 0 ... 7); out X0 ... X7.
//   c        4    5    6    7    0    1    2    3
//   output   X0   X1   X2   X3   X4   X5   X6   X7
//   k        0    1    2    3    0    3    2    1
//   a        l3   l3   ha   x    l3   ha   l3   l3
//   b        -    x    hb   hb   -    hb   hc   hd
module pdct8c_stage4 #(
    parameter W    = 12,
    parameter MODE = 0,
    parameter PIPE = 0
) (
    input  wire                clk,
    input  wire                rst,
    input  wire                en,
    input  wire [2:0]          c,
    input  wire                ax,                          // operand a: stage input
    input  wire                ah,                          // operand a: ha
    input  wire [1:0]          bs,                          // operand b: x, hb, hc, hd
    input  wire                k1,
    input  wire                lnw,                         // l0 - l2 take a word that waits
    input  wire                hw,                          // hc, hd load (x'''3, x'''2)
    input  wire [8:0]          sg,
    input  wire                ng,
    input  wire signed [W-1:0] x,
    output wire signed [W-1:0] y
);
    reg signed [W-1:0] l0, l1, l2, l3;
    reg signed [W-1:0] ha, hb, hc, hd;
    wire signed [W-1:0] a = ax ? x : (ah ? ha : l3);
    wire signed [W-1:0] b = bs[1] ? (bs[0] ? hd : hc) : (bs[0] ? hb : x);
    pdct_rotf #(.W(W), .MODE(MODE), .PIPE(PIPE)) u_rot (
        .clk(clk), .rst(rst), .en(en), .a(a), .b(b), .k({k1, c[0]}), .sg(sg), .ng(ng), .y(y));
    always @(posedge clk) begin
        if (rst) begin
            l0 <= 0; l1 <= 0; l2 <= 0; l3 <= 0;
            ha <= 0; hb <= 0; hc <= 0; hd <= 0;
        end else if (en) begin
            if (lnw) begin                                  // x'''0, 2, 1, 6, 5
                l0 <= x; l1 <= l0; l2 <= l1;
            end
            l3 <= l2;
            if (c[2] && !c[0]) ha <= x;                     // x'''3, x'''4
            if (c[1])          hb <= x;                     // x'''6, x'''4, x'''7
            if (hw) begin
                hc <= x;                                    // x'''3
                hd <= l2;                                   // x'''2
            end
        end
    end
endmodule

// ---------------------------------------------------------------- pipeline
module pdct8_compact #(
    parameter W    = 12,
    parameter MODE = 0,
    parameter PIPE = 0                                      // 0 ... 4: latency 19 + PIPE
) (
    input  wire                clk,
    input  wire                rst,
    input  wire                en,
    input  wire signed [W-1:0] x,
    output wire signed [W-1:0] y,
    output wire [2:0]          index,                       // k of X(k) at y
    output wire                full                         // the pipeline delivers outputs
);
    wire [2:0] c;
    wire       n7, n0, n23, n14, q1w, scale, fly, ax, k1, lnw, ng;
    wire [1:0] bs;
    wire [8:0] sg;
    pdct8c_ctrl #(.MODE(MODE), .PIPE(PIPE)) u_ctrl (
        .clk(clk), .rst(rst), .en(en), .c(c), .full(full), .n7(n7), .n0(n0), .n23(n23), .n14(n14),
        .q1w(q1w), .scale(scale), .fly(fly), .ax(ax), .k1(k1), .lnw(lnw), .bs(bs), .sg(sg), .ng(ng));
    assign index = c - PIPE[2:0];

    wire signed [W-1:0] s1, s2, s3;
    pdct8c_stage1 #(.W(W)) u_s1 (.clk(clk), .rst(rst), .en(en), .n7(n7), .n0(n0), .odd(c[0]), .x(x), .y(s1));
    pdct8c_stage2 #(.W(W), .MODE(MODE)) u_s2 (.clk(clk), .rst(rst), .en(en), .scale(scale), .fly(fly),
                                              .x(s1), .y(s2));
    pdct8c_stage3 #(.W(W)) u_s3 (.clk(clk), .rst(rst), .en(en), .n7(n7), .n23(n23), .n0(n0), .n14(n14),
                                 .q1w(q1w), .x(s2), .y(s3));
    pdct8c_stage4 #(.W(W), .MODE(MODE), .PIPE(PIPE)) u_s4 (
        .clk(clk), .rst(rst), .en(en), .c(c), .ax(ax), .ah(n14), .bs(bs), .k1(k1), .lnw(lnw), .hw(n7),
        .sg(sg), .ng(ng), .x(s3), .y(y));
endmodule
