// Registers around the design under test, four pins: a shift register feeds the inputs, the outputs
// go through two XOR stages.  Every timed path that can be critical lies inside the design.
module pnr_top #(
    parameter W    = 8,
    parameter MODE = 0,
    parameter ARCH = 1,
    parameter PIPE = 0
) (
    input  wire clk,
    input  wire rst_in,
    input  wire d,
    output reg  q
);
    reg [1:0] rs;
    reg [8:0] sh;
    reg       rst, vi;
    reg signed [7:0] xi;
    wire       vo;
    wire signed [W-1:0] yo;
    wire [5:0] io;
    reg [W+6:0] o1;
    reg [3:0]   o2;
    always @(posedge clk) begin
        rs <= {rs[0], rst_in};
        rst <= rs[1];
        sh <= {sh[7:0], d};
        vi <= sh[8];
        xi <= sh[7:0];
        o1 <= {vo, io, yo};
        o2 <= {^o1[W+6:12], ^o1[11:8], ^o1[7:4], ^o1[3:0]};
        q  <= ^o2;
    end
`ifdef TWOD
    pdct8_2d #(.W(W), .MODE(MODE), .ARCH(ARCH), .PIPE(PIPE)) dut (
        .clk(clk), .rst(rst), .in_valid(vi), .in_data(xi), .out_valid(vo), .out_data(yo), .out_u(io[2:0]), .out_v(io[5:3]));
`else
    assign io[5:3] = 3'd0;
`ifdef EVENODD
    dct8_evenodd #(.W(W), .CW(W)) dut (
`else
    pdct8_core #(.W(W), .MODE(MODE), .ARCH(ARCH), .PIPE(PIPE)) dut (
`endif
        .clk(clk), .rst(rst), .in_valid(vi), .in_data(xi), .out_valid(vo), .out_data(yo), .out_index(io[2:0]));
`endif
endmodule
