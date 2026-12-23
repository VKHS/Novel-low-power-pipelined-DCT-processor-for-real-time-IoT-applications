// Tops for the random stress runs (experiments/rtl_stress.py): both architectures side by side on
// the same input, clock enable and reset.
module stress_core #(
    parameter W    = 12,
    parameter MODE = 0,
    parameter PIPE = 0
) (
    input  wire                clk,
    input  wire                rst,
    input  wire                in_valid,
    input  wire signed [7:0]   in_data,
    output wire                v1,
    output wire signed [W-1:0] y1,
    output wire [2:0]          k1,
    output wire                v0,
    output wire signed [W-1:0] y0,
    output wire [2:0]          k0
);
    pdct8_core #(.W(W), .MODE(MODE), .ARCH(1), .PIPE(PIPE)) u_compact (
        .clk(clk), .rst(rst), .in_valid(in_valid), .in_data(in_data), .out_valid(v1), .out_data(y1), .out_index(k1));
    pdct8_core #(.W(W), .MODE(MODE), .ARCH(0)) u_fig5 (
        .clk(clk), .rst(rst), .in_valid(in_valid), .in_data(in_data), .out_valid(v0), .out_data(y0), .out_index(k0));
endmodule

module stress_2d #(
    parameter W    = 12,
    parameter MODE = 0,
    parameter PIPE = 0
) (
    input  wire                clk,
    input  wire                rst,
    input  wire                in_valid,
    input  wire signed [7:0]   in_data,
    output wire                v1,
    output wire signed [W-1:0] y1,
    output wire [5:0]          k1,
    output wire                v0,
    output wire signed [W-1:0] y0,
    output wire [5:0]          k0
);
    pdct8_2d #(.W(W), .MODE(MODE), .ARCH(1), .PIPE(PIPE)) u_compact (
        .clk(clk), .rst(rst), .in_valid(in_valid), .in_data(in_data), .out_valid(v1), .out_data(y1),
        .out_u(k1[2:0]), .out_v(k1[5:3]));
    pdct8_2d #(.W(W), .MODE(MODE), .ARCH(0)) u_fig5 (
        .clk(clk), .rst(rst), .in_valid(in_valid), .in_data(in_data), .out_valid(v0), .out_data(y0),
        .out_u(k0[2:0]), .out_v(k0[5:3]));
endmodule
