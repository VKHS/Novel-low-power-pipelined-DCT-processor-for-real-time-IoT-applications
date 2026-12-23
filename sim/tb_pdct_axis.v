// ============================================================================
// tb_pdct_axis.v -- the AXI4-Stream wrapper rtl/axis/pdct_axis.v
// ----------------------------------------------------------------------------
// Input: the samples of a golden vector set (+stim, bit 8 marks the valid clocks) in packets:
//   1  everything in one packet, no stalls: one beat per clock, one packet delay in all
//   2  random packets of 1 ... 4 frames, random pauses on both sides
//   3  single frames with idle gaps: the wrapper has to push the last words out by itself
//   4  packets that end inside a frame (completed with zeros) and unsigned samples are
//      covered by the comparison core below
//   5  a reset in the middle of a packet, then a clean packet
// Expected words: +expect for part 1; for every part the outputs of a second processor that gets
// the completed frames without any wrapper.  Checked in every clock: TVALID stays up and TDATA,
// TUSER, TLAST do not change until the beat is taken.  scripts/run_rtl.py runs this bench.
// ============================================================================
`timescale 1ns/1ps

module tb_pdct_axis;
    parameter TWOD     = 0;
    parameter W        = 12;
    parameter MODE     = 0;
    parameter ARCH     = 1;
    parameter PIPE     = 0;
    parameter UNSIGNED = 0;
    parameter N_STIM   = 1;
    parameter N_EXP    = 8;
    localparam FRAME   = TWOD ? 64 : 8;
    localparam LAT     = TWOD ? 103 + 2 * PIPE : 19 + PIPE;
    localparam TDW     = 8 * ((W + 7) / 8);
    localparam MAX     = 1 << 17;

    reg            clk, rstn;
    reg  [7:0]     s_data;
    reg            s_valid, s_last, m_ready;
    wire           s_ready, m_valid, m_last;
    wire [TDW-1:0] m_data;
    wire [5:0]     m_user;
    pdct_axis #(.TWOD(TWOD), .W(W), .MODE(MODE), .ARCH(ARCH), .PIPE(PIPE), .UNSIGNED(UNSIGNED)) dut (
        .aclk(clk), .aresetn(rstn), .s_axis_tdata(s_data), .s_axis_tvalid(s_valid), .s_axis_tready(s_ready), .s_axis_tlast(s_last),
        .m_axis_tdata(m_data), .m_axis_tvalid(m_valid), .m_axis_tready(m_ready), .m_axis_tlast(m_last), .m_axis_tuser(m_user));

    // ---- the comparison processor: gets the frames of `full` one after the other
    reg                 r_rst, r_valid;
    reg  signed [7:0]   r_data;
    wire                r_ov;
    wire signed [W-1:0] r_out;
    generate if (TWOD) begin : g_ref
        pdct8_2d #(.W(W), .MODE(MODE), .ARCH(ARCH), .PIPE(PIPE)) u (.clk(clk), .rst(r_rst), .in_valid(r_valid), .in_data(r_data), .out_valid(r_ov), .out_data(r_out),
                                                                    .out_u(), .out_v());
    end else begin : g_ref
        pdct8_core #(.W(W), .MODE(MODE), .ARCH(ARCH), .PIPE(PIPE)) u (.clk(clk), .rst(r_rst), .in_valid(r_valid), .in_data(r_data), .out_valid(r_ov), .out_data(r_out), .out_index());
    end endgenerate

    reg [8:0]     stim [0:N_STIM-1];
    reg [W-1:0]   gold [0:N_EXP-1];
    reg [7:0]     smp  [0:N_EXP-1];                 // the valid samples of the set
    reg [7:0]     full [0:MAX-1];                   // samples of all packets, completed frames
    reg [W-1:0]   want [0:MAX-1];
    reg [TDW-1:0] got  [0:MAX-1];
    reg [5:0]     gotu [0:MAX-1];
    reg           gotl [0:MAX-1];
    reg           wantl [0:MAX-1];
    integer       nfull, ngot, nwant, npos, errors, i, j, k, len, clocks, t0, gap_in, gap_out, seed, golden, packets;
    reg [8*256:1] f_stim, f_exp;
    reg signed [W-1:0]   narrow;
    reg signed [TDW-1:0] wide;

    initial clk = 1'b0;
    always #5 clk = ~clk;
    always @(posedge clk) begin
        clocks = clocks + 1;
        if (clocks > 400000) begin $display("FAIL: pdct_axis -- no progress in part %0d", k); $finish; end
    end

    // ---- receiver with random back-pressure; protocol checks
    reg            h_valid, h_last;
    reg  [TDW-1:0] h_data;
    reg  [5:0]     h_user;
    always @(posedge clk) begin
        if (!rstn) h_valid <= 1'b0;
        else begin
            if (h_valid && (!m_valid || m_data !== h_data || m_last !== h_last || m_user !== h_user)) begin
                if (errors < 10) $display("clock %0d: the beat changed before it was taken", clocks);
                errors = errors + 1;
            end
            h_valid <= m_valid && !m_ready; h_data <= m_data; h_last <= m_last; h_user <= m_user;
            if (m_valid && m_ready) begin
                got[ngot] = m_data; gotu[ngot] = m_user; gotl[ngot] = m_last; ngot = ngot + 1;
            end
        end
    end
    always @(negedge clk) m_ready = (gap_out == 0) || ($unsigned($random(seed)) % 100 >= gap_out);

    // ---- sender: one packet of `len` samples from smp[npos ...]
    task send;
        input integer n;
        integer q;
        begin
            for (q = 0; q < n; q = q + 1) begin
                while (gap_in != 0 && $unsigned($random(seed)) % 100 < gap_in) @(negedge clk);
                s_data = UNSIGNED ? smp[npos] ^ 8'h80 : smp[npos];
                s_last = (q == n - 1); s_valid = 1'b1;
                full[nfull] = smp[npos]; wantl[nfull] = 1'b0; nfull = nfull + 1;
                npos = (npos + 1) % N_EXP;
                #1 while (!s_ready) begin @(negedge clk); #1; end
                @(negedge clk);
                s_valid = 1'b0; s_last = 1'b0; s_data = 8'hxx;
            end
            while (nfull % FRAME != 0) begin full[nfull] = 8'd0; wantl[nfull] = 1'b0; nfull = nfull + 1; end
            wantl[nfull - 1] = 1'b1;
            packets = packets + 1;
        end
    endtask

    task drain;                                     // wait until every expected word has arrived
        begin
            t0 = clocks;
            while (ngot < nfull && clocks - t0 < 40 * (FRAME + LAT) + 4000) @(negedge clk);
            if (ngot != nfull) begin $display("part %0d: %0d words of %0d arrived", k, ngot, nfull); errors = errors + 1; end
        end
    endtask

    initial begin
        if (!$value$plusargs("stim=%s", f_stim) || !$value$plusargs("expect=%s", f_exp)) begin $display("FAIL: no vector files"); $finish; end
        $readmemh(f_stim, stim); $readmemh(f_exp, gold);
        j = 0;
        for (i = 0; i < N_STIM; i = i + 1) if (stim[i][8] && j < N_EXP) begin smp[j] = stim[i][7:0]; j = j + 1; end
        seed = 32'd2023; errors = 0; clocks = 0; ngot = 0; nfull = 0; npos = 0; gap_in = 0; gap_out = 0; packets = 0; golden = 0; k = 0;
        rstn = 1'b0; s_valid = 1'b0; s_last = 1'b0; s_data = 8'h00; m_ready = 1'b1; r_rst = 1'b1; r_valid = 1'b0; r_data = 8'd0;
        repeat (4) @(negedge clk);
        rstn = 1'b1;
        // ---- 5 (first): a packet that a reset cuts off
        k = 5; send(LAT + FRAME + 3); gap_out = 100; repeat (7) @(negedge clk);     // a beat is waiting now
        rstn = 1'b0; repeat (2) @(negedge clk);
        if (m_valid !== 1'b0) begin $display("part 5: TVALID is high during the reset"); errors = errors + 1; end
        rstn = 1'b1; gap_out = 0;
        ngot = 0; nfull = 0; npos = 0; packets = 0;
        // ---- 1: the whole set in one packet at full speed
        k = 1; t0 = clocks; i = clocks;
        send(N_EXP);
        if (clocks - i != N_EXP) begin $display("part 1: %0d clocks for %0d samples", clocks - i, N_EXP); errors = errors + 1; end
        i = clocks; drain;
        if (clocks - i > LAT + 3) begin $display("part 1: the last word came %0d clocks after the last sample", clocks - i); errors = errors + 1; end
        for (i = 0; i < N_EXP; i = i + 1) if (got[i][W-1:0] !== gold[i]) errors = errors + 1; else golden = golden + 1;
        // ---- 2: random packets, random stalls
        k = 2; gap_in = 30; gap_out = 40;
        repeat (60) begin len = FRAME * (1 + $unsigned($random(seed)) % 4); send(len); if ($unsigned($random(seed)) % 4 == 0) repeat ($unsigned($random(seed)) % 50) @(negedge clk); end
        drain;
        // ---- 3: single frames, idle gaps, no stalls: words leave without a following packet
        k = 3; gap_in = 0; gap_out = 0;
        repeat (12) begin
            send(FRAME); i = clocks; drain;
            if (clocks - i > LAT + 3) begin $display("part 3: the last word came %0d clocks after the last sample", clocks - i); errors = errors + 1; end
            repeat ($unsigned($random(seed)) % (2 * FRAME)) @(negedge clk);
        end
        // ---- 4: packets that end inside a frame
        k = 4; gap_in = 20; gap_out = 20;
        repeat (40) send(1 + $unsigned($random(seed)) % (2 * FRAME));
        drain;
        repeat (4 * FRAME) @(negedge clk);          // nothing may follow
        if (ngot != nfull) begin $display("%0d words, %0d expected", ngot, nfull); errors = errors + 1; end
        // ---- the comparison processor
        r_rst = 1'b0; nwant = 0;
        for (i = 0; i < nfull + LAT; i = i + 1) begin
            r_valid = 1'b1; r_data = (i < nfull) ? full[i] : 8'd0;
            #1 if (r_ov) begin want[nwant] = r_out; nwant = nwant + 1; end
            @(negedge clk);
        end
        for (i = 0; i < nfull; i = i + 1) begin
            narrow = want[i]; wide = narrow;            // sign-extended to whole bytes
            if (got[i] !== wide || gotl[i] !== wantl[i] || gotu[i] !== i % FRAME) begin
                if (errors < 10) $display("word %0d: %h last %b place %0d, expected %h last %b place %0d", i, got[i], gotl[i], gotu[i], wide, wantl[i], i % FRAME);
                errors = errors + 1;
            end
        end
        if (errors == 0) $display("PASS: pdct_axis %s W=%0d MODE=%0d PIPE=%0d -- %0d packets, %0d words, %0d of them golden", TWOD ? "8x8" : "1-D", W, MODE, PIPE, packets, nfull, golden);
        else             $display("FAIL: pdct_axis %s W=%0d MODE=%0d PIPE=%0d -- %0d errors", TWOD ? "8x8" : "1-D", W, MODE, PIPE, errors);
        $finish;
    end
endmodule
