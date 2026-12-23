// ============================================================================
// tb_pdct8_core.v -- self-checking test bench for pdct8_core
// ----------------------------------------------------------------------------
// Streams vectors/<set>_stim.hex ({in_valid, in_data} per clock, including
// paused clocks) and checks every valid output word against
// vectors/<set>_expect.hex bit for bit, the out_index sequence, and the clock
// of the first valid output (vectors/manifest.json: first_out_clock).
//
//   iverilog -g2005 -s tb_pdct8_core -P tb_pdct8_core.W=12 -o build/tb rtl/*.v sim/tb_pdct8_core.v
//   vvp build/tb +stim=vectors/p8_paper_w12_stim.hex +expect=vectors/p8_paper_w12_expect.hex
//
// ARCH and PIPE go to the design; PIPE more enabled clocks follow the stimulus so that a deeper
// pipeline empties.  With NETLIST defined the design is a synthesised netlist without parameters
// (scripts/run_synth.py).  scripts/run_rtl.py runs every set with its parameters.
// ============================================================================
`timescale 1ns/1ps

module tb_pdct8_core;
    parameter W         = 12;
    parameter MODE      = 0;
    parameter N_STIM    = 905;
    parameter N_EXP     = 768;
    parameter FIRST_OUT = 23;
    parameter ARCH      = 1;
    parameter PIPE      = 0;

    reg                 clk, rst, in_valid;
    reg  signed [7:0]   in_data;
    wire                out_valid;
    wire [2:0]          out_index;
    wire signed [W-1:0] out_data;

`ifdef NETLIST
    pdct8_core dut (
`else
    pdct8_core #(.W(W), .MODE(MODE), .B_IN(8), .F_IN(0), .ARCH(ARCH), .PIPE(PIPE)) dut (
`endif
        .clk(clk), .rst(rst), .in_valid(in_valid), .in_data(in_data),
        .out_valid(out_valid), .out_data(out_data), .out_index(out_index));

    reg [8:0]       stim [0:N_STIM-1];
    reg [W-1:0]     expv [0:N_EXP-1];
    reg [8*512-1:0] stim_file, exp_file;
    integer         i, n_out, errors, cyc;
    reg             running;

    initial clk = 1'b0;
    always #5 clk = ~clk;

    // the DUT samples on rising edges; this block sees the values of the clock
    // that is ending (non-blocking updates come after it)
    always @(posedge clk) begin
        if (running) begin
            if (out_valid === 1'b1) begin
                if (n_out == 0 && cyc != FIRST_OUT) begin
                    $display("LATENCY ERROR: first output at clock %0d, expected %0d", cyc, FIRST_OUT);
                    errors = errors + 1;
                end
                if (n_out >= N_EXP) begin
                    $display("ERROR: unexpected output #%0d at clock %0d", n_out, cyc);
                    errors = errors + 1;
                end else begin
                    if (out_data !== expv[n_out]) begin
                        if (errors < 10)
                            $display("MISMATCH #%0d (clock %0d): got %h, expected %h", n_out, cyc, out_data, expv[n_out]);
                        errors = errors + 1;
                    end
                    if (out_index !== (n_out % 8)) begin
                        $display("INDEX ERROR #%0d: out_index %0d", n_out, out_index);
                        errors = errors + 1;
                    end
                end
                n_out = n_out + 1;
            end else if (out_valid !== 1'b0) begin
                $display("ERROR: out_valid unknown at clock %0d", cyc);
                errors = errors + 1;
            end
            cyc = cyc + 1;
        end
    end

    initial begin
        if (!$value$plusargs("stim=%s", stim_file))
            stim_file = "vectors/p8_paper_w12_stim.hex";
        if (!$value$plusargs("expect=%s", exp_file))
            exp_file = "vectors/p8_paper_w12_expect.hex";
        $readmemh(stim_file, stim);
        $readmemh(exp_file, expv);

        rst = 1'b1; in_valid = 1'b0; in_data = 8'd0;
        n_out = 0; errors = 0; cyc = 0; running = 1'b0;
        repeat (4) @(posedge clk);
        @(negedge clk);
        rst = 1'b0;

        for (i = 0; i < N_STIM + PIPE; i = i + 1) begin
            in_valid = (i < N_STIM) ? stim[i][8] : 1'b1;
            in_data  = (i < N_STIM) ? stim[i][7:0] : 8'd0;
            running  = 1'b1;
            @(negedge clk);
        end
        running = 1'b0;
        in_valid = 1'b0;
        @(negedge clk);

        if (n_out != N_EXP) begin
            $display("ERROR: %0d outputs, expected %0d", n_out, N_EXP);
            errors = errors + 1;
        end
        if (errors == 0)
            $display("PASS: pdct8_core W=%0d MODE=%0d ARCH=%0d PIPE=%0d -- %0d coefficients bit-exact, first output at clock %0d",
                     W, MODE, ARCH, PIPE, N_EXP, FIRST_OUT);
        else
            $display("FAIL: pdct8_core W=%0d MODE=%0d ARCH=%0d PIPE=%0d -- %0d errors", W, MODE, ARCH, PIPE, errors);
        $finish;
    end
endmodule
