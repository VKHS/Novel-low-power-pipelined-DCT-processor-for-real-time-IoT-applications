// Applies one sample per clock to a gate-level netlist and dumps the activity of every net.
`timescale 1ns/1ps
module tb;
    parameter integer N = 4096;                      // clocks with activity
    parameter real    PERIOD = 10.0;
    reg clk, rst, in_valid;
    reg signed [7:0] in_data;
    reg [7:0] mem [0:N-1];
    wire out_valid;
    integer i, seen;
    `DUT dut (.clk(clk), .rst(rst), .in_valid(in_valid), .in_data(in_data), .out_valid(out_valid));
    always #(PERIOD / 2.0) clk = ~clk;
    always @(posedge clk) if (out_valid === 1'b1) seen = seen + 1;
    initial begin
        $readmemh("activity.hex", mem);
        clk = 1'b0; rst = 1'b1; in_valid = 1'b0; in_data = 8'd0; seen = 0;
        repeat (4) @(posedge clk);
        #(PERIOD / 10.0) rst = 1'b0; in_valid = 1'b1;
        for (i = 0; i < 64; i = i + 1) begin in_data = mem[i]; @(posedge clk); #(PERIOD / 10.0); end
        $dumpfile("activity.vcd");
        $dumpvars(0, dut);
        for (i = 64; i < N; i = i + 1) begin in_data = mem[i]; @(posedge clk); #(PERIOD / 10.0); end
        $display("outputs %0d", seen);
        $finish;
    end
endmodule
