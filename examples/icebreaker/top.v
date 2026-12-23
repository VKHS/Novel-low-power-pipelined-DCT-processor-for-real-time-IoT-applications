// ============================================================================
// The processor tests itself on an iCEBreaker (iCE40 UP5K, 12 MHz clock).
//
//   green LED   flashes about three times a second: every run of the self-test returned the
//               signature of the bit-accurate model
//   red LED     a run failed (stays on until the button is pressed)
//   UART        115200 baud, 8N1: one line per run, for example "PDCT BF040433 PASS"
//   button      reset
//
// Each run sends 512 frames through pdct8_core and compares a CRC-32 of all 4,096 output words
// (rtl/pdct8_selftest.v).  For another board change icebreaker.pcf and CLK_HZ.
// ============================================================================
module top #(
    parameter W      = 8,
    parameter MODE   = 0,
    parameter ARCH   = 1,
    parameter PIPE   = 0,
    parameter CLK_HZ = 12000000,
    parameter BAUD   = 115200,
    parameter RATE   = 21                            // one run every 2^(RATE + 1) clocks
) (
    input  wire CLK,
    input  wire BTN_N,
    output wire LEDR_N,
    output wire LEDG_N,
    output wire TX
);
    // ---- reset: 15 clocks after power-up and while the button is pressed
    reg [3:0] por = 4'd0;
    reg       btn0, btn1;
    wire      rst = (por != 4'd15);
    always @(posedge CLK) begin
        btn0 <= BTN_N;
        btn1 <= btn0;
        if (!btn1) por <= 4'd0;
        else if (rst) por <= por + 4'd1;
    end

    // ---- the self-test, again and again
    reg  [RATE:0] tick;
    wire          start = (tick == 0);
    wire          busy, done, pass;
    wire [31:0]   signature;
    wire          ov;
    wire signed [W-1:0] od;
    wire [2:0]    oi;
    pdct8_selftest #(.W(W), .MODE(MODE), .ARCH(ARCH), .PIPE(PIPE)) u_dct (
        .clk(CLK), .rst(rst), .test(start && !rst), .busy(busy), .done(done), .pass(pass), .signature(signature),
        .in_valid(1'b0), .in_data(8'sd0), .out_valid(ov), .out_data(od), .out_index(oi));

    reg done_q, failed;
    wire finished = done && !done_q;
    always @(posedge CLK)
        if (rst) begin
            tick <= 0; done_q <= 1'b0; failed <= 1'b0;
        end else begin
            tick   <= tick + 1'b1;
            done_q <= done;
            if (finished && !pass) failed <= 1'b1;
        end
    assign LEDG_N = !(done && pass && !tick[RATE]);   // lit in the first half of a period
    assign LEDR_N = !failed;

    // ---- one line of text per run
    localparam integer DIV = CLK_HZ / BAUD;
    reg  [4:0]  at;                                  // character; 20: nothing to send
    reg  [31:0] hex;
    reg         good;
    reg  [15:0] div;
    reg  [3:0]  bitn;                                // 0 idle, 1 start bit, 2-9 data, 10 stop bit
    reg  [7:0]  ch;
    wire [3:0]  h = hex[31:28];
    always @(*)
        case (at)
            5'd0:  ch = "P";
            5'd1:  ch = "D";
            5'd2:  ch = "C";
            5'd3:  ch = "T";
            5'd4, 5'd13: ch = " ";
            5'd14: ch = good ? "P" : "F";
            5'd15: ch = "A";
            5'd16: ch = good ? "S" : "I";
            5'd17: ch = good ? "S" : "L";
            5'd18: ch = 8'h0d;
            5'd19: ch = 8'h0a;
            default: ch = (h < 4'd10) ? 8'h30 + {4'd0, h} : 8'h37 + {4'd0, h};
        endcase
    assign TX = (bitn == 4'd0 || bitn == 4'd10) ? 1'b1 : (bitn == 4'd1) ? 1'b0 : ch[bitn - 4'd2];
    always @(posedge CLK)
        if (rst) begin
            at <= 5'd20; bitn <= 4'd0; div <= 16'd0; hex <= 32'd0; good <= 1'b0;
        end else if (finished) begin
            at <= 5'd0; bitn <= 4'd1; div <= 16'd0; hex <= signature; good <= pass;
        end else if (at != 5'd20) begin
            if (div == DIV - 1) begin
                div <= 16'd0;
                if (bitn == 4'd10) begin
                    if (at >= 5'd5 && at <= 5'd12) hex <= {hex[27:0], 4'd0};
                    at   <= at + 5'd1;
                    bitn <= (at == 5'd19) ? 4'd0 : 4'd1;
                end else
                    bitn <= bitn + 4'd1;
            end else
                div <= div + 16'd1;
        end
endmodule
