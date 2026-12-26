// Simulation of the board: reads the text on the serial line and watches the two LEDs.
//   -D NETLIST   the device under test is the netlist of Artix-7 cells that Yosys wrote,
//                at the real clock and baud rate; one run is enough
`timescale 1ns/1ps
module tb_arty;
    reg  clk = 1'b0;
    wire green, red, tx;
`ifdef NETLIST
    localparam DIV = 868, LINES = 1;                 // 100 MHz / 115200 baud
    top_arty dut (.CLK100MHZ(clk), .ck_rst(1'b1), .led0_g(green), .led0_r(red), .uart_rxd_out(tx));
`else
    localparam DIV = 16, LINES = 3;
    top_arty #(.CLK_HZ(16), .BAUD(1), .RATE(13)) dut (.CLK100MHZ(clk), .ck_rst(1'b1), .led0_g(green), .led0_r(red), .uart_rxd_out(tx));
`endif
    always #5 clk = ~clk;                            // 100 MHz
    reg [7:0] c;
    reg [8*18:1] line;
    integer i, lines;
    initial begin
        lines = 0; line = 0;
        while (lines < LINES) begin
            @(negedge tx);                           // start bit
            repeat (DIV + DIV / 2) @(posedge clk);
            for (i = 0; i < 8; i = i + 1) begin c[i] = tx; repeat (DIV) @(posedge clk); end
            if (c == 8'h0a) begin
                lines = lines + 1; $display("UART: %0s", line);
                if (line[8*4:1] != "PASS") begin $display("FAIL: unexpected text"); $finish; end
                line = 0;
            end else if (c != 8'h0d) line = {line, c};
        end
        if (red !== 1'b0) begin $display("FAIL: the red LED is on"); $finish; end
        $display("PASS: %0d run(s), red LED off", LINES);
        $finish;
    end
    initial begin #20000000 $display("FAIL: nothing on the serial line"); $finish; end
endmodule
