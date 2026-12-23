// ============================================================================
// tb_pdct8_selftest.v -- the on-chip self-test of pdct8_selftest
// ----------------------------------------------------------------------------
// 1  starts the self-test and expects done and pass;
// 2  sends one frame in normal operation afterwards and expects X0 ... X7 of a
//    constant frame (the core comes back clean);
// 3  forces one register bit of the core and expects the self-test to fail.
//    FAULT = 0 leaves this step out.
// scripts/run_rtl.py runs it for several word lengths, both architectures.
// ============================================================================
`timescale 1ns/1ps

module tb_pdct8_selftest;
    parameter W     = 8;
    parameter MODE  = 0;
    parameter ARCH  = 1;
    parameter PIPE  = 0;
    parameter FAULT = 1;

    reg                 clk, rst, test, in_valid;
    reg  signed [7:0]   in_data;
    wire                busy, done, pass, out_valid;
    wire [31:0]         signature;
    wire signed [W-1:0] out_data;
    wire [2:0]          out_index;
    integer             i, clocks, errors, words;
    reg signed [W-1:0]  dc;

    pdct8_selftest #(.W(W), .MODE(MODE), .ARCH(ARCH), .PIPE(PIPE)) dut (
        .clk(clk), .rst(rst), .test(test), .busy(busy), .done(done), .pass(pass), .signature(signature),
        .in_valid(in_valid), .in_data(in_data), .out_valid(out_valid), .out_data(out_data), .out_index(out_index));

    initial clk = 1'b0;
    always #5 clk = ~clk;

    task selftest;
        begin
            @(negedge clk); test = 1'b1;
            @(negedge clk); test = 1'b0;
            clocks = 1;
            while (!done && clocks < 20000) begin @(negedge clk); clocks = clocks + 1; end
        end
    endtask

    always @(posedge clk)                      // step 2: a constant frame c gives X0 = 2 c, others 0
        if (out_valid && words < 8) begin
            if (out_index !== words[2:0]) errors = errors + 1;
            if (words == 0) dc = out_data;
            else if (out_data !== 0) errors = errors + 1;
            words = words + 1;
        end

    initial begin
        rst = 1'b1; test = 1'b0; in_valid = 1'b0; in_data = 8'd0; errors = 0; words = 0; dc = 0;
        repeat (3) @(negedge clk);
        rst = 1'b0;
        selftest;
        if (!done || !pass) begin $display("self-test: done %b pass %b signature %h", done, pass, signature); errors = errors + 1; end
        for (i = 0; i < 8 + 30 + PIPE; i = i + 1) begin
            in_valid = 1'b1; in_data = (i < 8) ? 8'sd64 : 8'sd0; @(negedge clk);
        end
        in_valid = 1'b0;
        if (words != 8 || dc !== (128 <<< (W - 8)) >>> 1) begin
            $display("normal operation: %0d words, X0 = %0d", words, dc); errors = errors + 1;
        end
        if (FAULT) begin
            if (ARCH == 1) force dut.u_core.x[W-2] = 1'b0;
            else           force dut.u_core.x[W-2] = 1'b1;
            selftest;
            if (!done || pass) begin $display("a forced data bit was not noticed"); errors = errors + 1; end
        end
        if (errors == 0)
            $display("PASS: pdct8_selftest W=%0d MODE=%0d ARCH=%0d PIPE=%0d -- signature ok after %0d clocks%0s",
                     W, MODE, ARCH, PIPE, clocks, FAULT ? ", forced fault found" : "");
        else
            $display("FAIL: pdct8_selftest W=%0d MODE=%0d ARCH=%0d PIPE=%0d -- %0d errors", W, MODE, ARCH, PIPE, errors);
        $finish;
    end
endmodule
