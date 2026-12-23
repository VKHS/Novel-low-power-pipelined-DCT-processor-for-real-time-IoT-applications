// ============================================================================
// 8 x 8 2-D DCT: row core -> 64-word transpose memory -> column core.
//   Row core   pdct8_core, 8-bit samples (pixel - 128), rows of the block in
//              raster order; outputs DCT/sqrt2 with F_r = W - 9 fraction bits.
//   Memory     one 64 x W buffer; the word read (registered, like a block RAM)
//              and the word written share the address.  The address map
//              alternates between i and {i[2:0], i[5:3]} from block to block,
//              so block b - 1 leaves in column order while block b arrives.
//   Column core pdct8_core with B_IN = 9, F_IN = W - 9 (one rounding step on
//              entry); it runs from the first word of block 0 on.
// Output: X(u, v) of each block in column order (v outer, u inner), the 2-D
// orthonormal DCT / 2 with W - 10 fraction bits.  First output LATENCY_2D =
// 103 enabled clocks after the first pixel; then one word per enabled clock.
// ============================================================================
module pdct8_2d #(
    parameter W    = 12,
    parameter MODE = 0,
    parameter ARCH = 1,                             // 1: compact cores, 0: cores of Fig. 5
    parameter PIPE = 0                              // 0 ... 4 (ARCH 1): latency 103 + 2 PIPE
) (
    input  wire               clk,
    input  wire               rst,
    input  wire               in_valid,          // global clock enable
    input  wire signed [7:0]  in_data,
    output wire               out_valid,
    output wire signed [W-1:0] out_data,
    output reg  [2:0]         out_u,
    output reg  [2:0]         out_v
);
    wire               rv;
    wire signed [W-1:0] ry;
    wire [2:0]         r_idx;
    pdct8_core #(.W(W), .MODE(MODE), .B_IN(8), .F_IN(0), .ARCH(ARCH), .PIPE(PIPE)) u_row (
        .clk(clk), .rst(rst), .in_valid(in_valid), .in_data(in_data),
        .out_valid(rv), .out_data(ry), .out_index(r_idx));

    reg signed [W-1:0] mem [0:63];
    reg signed [W-1:0] mr;
    reg [5:0]          i;
    reg                p;
    reg                started;
    wire [5:0]         addr = p ? {i[2:0], i[5:3]} : i;

    always @(posedge clk) begin
        if (rst) begin
            i <= 6'd0;
            p <= 1'b0;
            started <= 1'b0;
            mr <= 0;
        end else if (rv) begin
            mr <= mem[addr];
            mem[addr] <= ry;
            i <= i + 6'd1;
            if (i == 6'd63) p <= ~p;
            if (p && i == 6'd0) started <= 1'b1;
        end
    end

    wire       c_en = in_valid && started;
    wire [2:0] c_idx;
    pdct8_core #(.W(W), .MODE(MODE), .B_IN(9), .F_IN(W - 9), .ARCH(ARCH), .PIPE(PIPE)) u_col (
        .clk(clk), .rst(rst), .in_valid(c_en), .in_data(mr),
        .out_valid(out_valid), .out_data(out_data), .out_index(c_idx));

    always @(posedge clk) begin
        if (rst) begin
            out_u <= 3'd0;
            out_v <= 3'd0;
        end else if (out_valid) begin
            out_u <= out_u + 3'd1;
            if (out_u == 3'd7) out_v <= out_v + 3'd1;
        end
    end
endmodule
