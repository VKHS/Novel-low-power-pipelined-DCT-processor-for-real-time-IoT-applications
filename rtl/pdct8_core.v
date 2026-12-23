// ============================================================================
// Pipelined 8-point DCT processor (Khalili Sadaghiani & Forouzandeh, J. Real-
// Time Image Processing 20:49, 2023, Fig. 5): four stages, in-order input and
// output, one sample per clock.
//
//   in_valid  global clock enable: the whole pipeline advances one clock when
//             it is 1, so the input may pause at any point.  Frames follow
//             each other without gaps in the enabled clocks; after the last
//             frame, LATENCY = 19 more enabled clocks (any data) flush the outputs.
//   in_data   input word: B_IN integer bits and F_IN fraction bits (signed)
//   out_data  X0 ... X7 = orthonormal DCT / sqrt(2), W bits, F = W - B_IN - 1
//             fraction bits; out_index gives k of X(k)
//
// MODE 0: constants of the paper (Table 1, Fig. 6, 0.1011_2); MODE 1: fine.
// ARCH 1: compact architecture (pdct8_compact.v, one real rotation output per
//         clock); ARCH 0: the pipeline as drawn in Fig. 5 (pdct8_stage1-4.v).
//         Both give the same words on the same clocks.
// PIPE 0 ... 4: extra register levels in the rotation unit of ARCH 1 for a
//         higher clock; LATENCY = 19 + PIPE.
// ============================================================================
module pdct8_core #(
    parameter W    = 12,
    parameter MODE = 0,
    parameter B_IN = 8,
    parameter F_IN = 0,
    parameter ARCH = 1,
    parameter PIPE = 0
) (
    input  wire                     clk,
    input  wire                     rst,
    input  wire                     in_valid,
    input  wire signed [B_IN+F_IN-1:0] in_data,
    output wire                     out_valid,
    output wire signed [W-1:0]      out_data,
    output wire [2:0]               out_index
);
    // Input alignment.  The word has F = W - B_IN - 1 fraction bits.  The comparison is written with
    // positive numbers only: tools that override parameters may treat them as unsigned.
    localparam LEFT  = (W >= B_IN + F_IN + 1) ? 1 : 0;
    localparam ALIGN = LEFT ? W - (B_IN + F_IN + 1) : 0;
    wire signed [W-1:0] x;
    generate if (LEFT) begin : g_left
        assign x = in_data <<< ALIGN;
    end else begin : g_right                 // one bit too many: / 2 with von Neumann rounding
        wire signed [B_IN+F_IN-1:0] h = {in_data[B_IN+F_IN-1], in_data[B_IN+F_IN-1:2],
                                         in_data[1] | in_data[0]};
        assign x = h;
    end endgenerate

    generate if (ARCH == 0) begin : g_fig5
        // ------------------------------------------------------------ four stages of Fig. 5
        wire signed [W-1:0] s1, s2, s3;
        pdct8_stage1 #(.W(W))               u_s1 (.clk(clk), .rst(rst), .en(in_valid), .x(x),  .y(s1));
        pdct8_stage2 #(.W(W))               u_s2 (.clk(clk), .rst(rst), .en(in_valid), .x(s1), .y(s2));
        pdct8_stage3 #(.W(W), .MODE(MODE))  u_s3 (.clk(clk), .rst(rst), .en(in_valid), .x(s2), .y(s3));
        pdct8_stage4 #(.W(W), .MODE(MODE))  u_s4 (.clk(clk), .rst(rst), .en(in_valid), .x(s3), .y(out_data));

        localparam LATENCY = 19;
        reg [4:0] fill;                       // enabled clocks since reset, up to LATENCY
        reg [2:0] index;
        assign out_valid = in_valid && (fill == LATENCY);
        assign out_index = index;
        always @(posedge clk) begin
            if (rst) begin
                fill  <= 5'd0;
                index <= 3'd0;
            end else if (in_valid) begin
                if (fill != LATENCY) fill <= fill + 5'd1;
                if (out_valid) index <= index + 3'd1;
            end
        end
    end else begin : g_compact
        wire full;
        pdct8_compact #(.W(W), .MODE(MODE), .PIPE(PIPE)) u_pipe (
            .clk(clk), .rst(rst), .en(in_valid), .x(x), .y(out_data), .index(out_index), .full(full));
        assign out_valid = in_valid && full;
    end endgenerate
endmodule
