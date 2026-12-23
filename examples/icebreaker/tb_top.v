// Simulation of the board: reads the text on the UART line and watches the LEDs.
//   FAULT = 1       forces one output bit of the core in the second run; the board must say FAIL
//   -D BITSTREAM    the device under test is the logic decoded from the finished bitstream
//                   (icebox_vlog), at the real clock and baud rate; one run is enough
`timescale 1ns/1ps
module tb_top;
    parameter FAULT = 0;
    reg  clk = 1'b0, btn_n = 1'b1;
    wire red_n, green_n, tx;
`ifdef BITSTREAM
    localparam DIV = 104, LINES = 1;                 // 12 MHz / 115200 baud
    chip dut (.CLK(clk), .BTN_N(btn_n), .LEDR_N(red_n), .LEDG_N(green_n), .TX(tx));
`else
    localparam DIV = 16, LINES = 3;
    top #(.CLK_HZ(16), .BAUD(1), .RATE(13)) dut (.CLK(clk), .BTN_N(btn_n), .LEDR_N(red_n), .LEDG_N(green_n), .TX(tx));
`endif
    always #41.667 clk = ~clk;                       // 12 MHz
    reg [7:0] c;
    reg [8*18:1] line;
    integer i, lines, flashes;
    initial flashes = 0;
    always @(negedge green_n) flashes = flashes + 1;
    initial begin
        lines = 0; line = 0;
        while (lines < LINES) begin
            @(negedge tx);                           // start bit
            repeat (DIV + DIV / 2) @(posedge clk);
            for (i = 0; i < 8; i = i + 1) begin c[i] = tx; repeat (DIV) @(posedge clk); end
            if (c == 8'h0a) begin
                lines = lines + 1; $display("UART: %0s", line);
                if (line[8*4:1] != ((FAULT && lines > 1) ? "FAIL" : "PASS")) begin $display("FAIL: unexpected text"); $finish; end
                line = 0;
`ifndef BITSTREAM
                if (FAULT) force dut.u_dct.u_core.out_data[0] = 1'b1;
`endif
            end else if (c != 8'h0d) line = {line, c};
        end
        if (red_n !== !FAULT || (!FAULT && flashes < LINES)) begin $display("FAIL: LEDs, red %b, %0d green flashes", !red_n, flashes); $finish; end
        $display("PASS: %0d run(s), red LED %0s", LINES, red_n ? "off" : "on");
        $finish;
    end
    initial begin #20000000 $display("FAIL: nothing on the UART line"); $finish; end
endmodule
