// ============================================================================
// AXI4-Stream wrapper of the two processors.
//
//   TWOD 0    pdct8_core: frames of 8 samples, X0 ... X7
//   TWOD 1    pdct8_2d:   blocks of 64 pixels in raster order, X(u, v) in column order
//
//   s_axis    one sample per beat.  A packet is any number of frames; TLAST marks its last
//             sample.  A packet that ends inside a frame is completed with zero samples.
//   m_axis    one coefficient per beat, sign-extended to whole bytes.  TUSER is its place in
//             the frame (k, or {v, u}); TLAST marks the last coefficient of a packet.
//
// One beat per clock in and out, also from packet to packet.  When nothing follows a TLAST, the
// wrapper feeds empty frames by itself until the last coefficient has left, so results never wait
// for the next packet; in the middle of a packet a pause of the input pauses the pipeline.
// Back-pressure acts on the clock enable of the pipeline: it needs no output buffer.
//
//   UNSIGNED 1   samples are 0 ... 255; 128 is subtracted at the input (level shift of JPEG)
// The other parameters are those of pdct8_core.  Test bench: sim/tb_pdct_axis.v.
// ============================================================================
module pdct_axis #(
    parameter TWOD     = 0,
    parameter W        = 12,
    parameter MODE     = 0,
    parameter ARCH     = 1,
    parameter PIPE     = 0,
    parameter UNSIGNED = 0,
    parameter TDW      = 8 * ((W + 7) / 8)          // width of m_axis_tdata
) (
    input  wire           aclk,
    input  wire           aresetn,
    input  wire [7:0]     s_axis_tdata,
    input  wire           s_axis_tvalid,
    output wire           s_axis_tready,
    input  wire           s_axis_tlast,
    output reg  [TDW-1:0] m_axis_tdata,
    output reg            m_axis_tvalid,
    input  wire           m_axis_tready,
    output reg            m_axis_tlast,
    output reg  [5:0]     m_axis_tuser
);
    localparam LATENCY = (TWOD != 0) ? 103 + 2 * PIPE : 19 + PIPE;
    localparam NB      = (TWOD != 0) ? 6 : 3;        // log2 of the frame length
    localparam CB      = 7;                          // LATENCY <= 111

    reg  [NB-1:0] n;                                 // place of the next sample in its frame
    reg           inpkt;                             // inside a packet: only its samples enter
    reg           pad;                               // TLAST came early: complete the frame
    reg  [CB-1:0] quiet;                             // samples since the last one of a packet
    wire          slot  = !m_axis_tvalid || m_axis_tready;
    wire          left  = (quiet != LATENCY[CB-1:0]);     // words of a packet are still inside
    wire          at_start = (n == {NB{1'b0}});
    wire          at_end   = (n == {NB{1'b1}});

    assign        s_axis_tready = slot && !pad && (inpkt || at_start);
    wire          take = s_axis_tvalid && s_axis_tready;
    wire          feed = slot && (pad || (!inpkt && (!at_start || (left && !s_axis_tvalid))));
    wire          en   = take || feed;
    wire          real_in = take || pad;             // the sample belongs to a packet
    wire          last_in = at_end && (pad || (take && s_axis_tlast));
    wire [7:0]    data = !take ? 8'd0 : ((UNSIGNED != 0) ? {~s_axis_tdata[7], s_axis_tdata[6:0]} : s_axis_tdata);

    always @(posedge aclk) begin
        if (!aresetn) begin
            n <= {NB{1'b0}}; inpkt <= 1'b0; pad <= 1'b0; quiet <= LATENCY[CB-1:0];
        end else if (en) begin
            n <= n + 1'b1;
            if (take) begin
                inpkt <= !s_axis_tlast;
                pad  <= s_axis_tlast && !at_end;
            end else if (at_end) begin
                pad  <= 1'b0;
            end
            if (real_in)   quiet <= {CB{1'b0}};
            else if (left) quiet <= quiet + 1'b1;
        end
    end

    // Marks that travel with the samples.  No reset: the processor holds out_valid low for LATENCY
    // samples after a reset, and by then these lines carry only new marks.
    reg [LATENCY-1:0] real_q, last_q;
    always @(posedge aclk)
        if (en) begin
            real_q <= {real_q[LATENCY-2:0], real_in};
            last_q <= {last_q[LATENCY-2:0], last_in};
        end

    wire                valid;
    wire signed [W-1:0] word;
    wire signed [TDW-1:0] wide = word;               // sign extension to whole bytes
    wire [5:0]          place;
    generate if (TWOD != 0) begin : g_2d
        pdct8_2d #(.W(W), .MODE(MODE), .ARCH(ARCH), .PIPE(PIPE)) u_dct (
            .clk(aclk), .rst(!aresetn), .in_valid(en), .in_data(data),
            .out_valid(valid), .out_data(word), .out_u(place[2:0]), .out_v(place[5:3]));
    end else begin : g_1d
        assign place[5:3] = 3'd0;
        pdct8_core #(.W(W), .MODE(MODE), .ARCH(ARCH), .PIPE(PIPE)) u_dct (
            .clk(aclk), .rst(!aresetn), .in_valid(en), .in_data(data),
            .out_valid(valid), .out_data(word), .out_index(place[2:0]));
    end endgenerate

    always @(posedge aclk) begin
        if (!aresetn) begin
            m_axis_tvalid <= 1'b0;
        end else if (slot) begin
            m_axis_tvalid <= valid && real_q[LATENCY-1];
        end
        if (slot) begin
            m_axis_tdata <= wide;
            m_axis_tlast <= last_q[LATENCY-1];
            m_axis_tuser <= place;
        end
    end
endmodule
