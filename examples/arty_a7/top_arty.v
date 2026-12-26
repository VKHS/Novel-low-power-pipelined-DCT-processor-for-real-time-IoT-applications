// ============================================================================
// The processor tests itself on a Digilent Arty A7 (Artix-7 XC7A35T, the family of the
// XC7A25T of the paper).  The design is the one of ../icebreaker/top.v on the 100 MHz
// clock of the board.
//
//   green LED (LD0)   flashes about three times a second: every run of the self-test returned
//                     the signature of the bit-accurate model
//   red LED (LD0)     a run failed (stays on until the reset button is pressed)
//   USB serial port   115200 baud, 8N1: "PDCT BF040433 PASS" after every run
//   red RESET button  reset
// ============================================================================
module top_arty #(
    parameter W      = 8,
    parameter MODE   = 0,
    parameter PIPE   = 4,
    parameter CLK_HZ = 100000000,
    parameter BAUD   = 115200,
    parameter RATE   = 24                            // one run every 2^(RATE + 1) clocks
) (
    input  wire CLK100MHZ,
    input  wire ck_rst,                              // low while the button is pressed
    output wire led0_g,
    output wire led0_r,
    output wire uart_rxd_out                         // received by the PC
);
    wire green_n, red_n;
    top #(.W(W), .MODE(MODE), .PIPE(PIPE), .CLK_HZ(CLK_HZ), .BAUD(BAUD), .RATE(RATE)) u_top (
        .CLK(CLK100MHZ), .BTN_N(ck_rst), .LEDR_N(red_n), .LEDG_N(green_n), .TX(uart_rxd_out));
    assign led0_g = ~green_n;
    assign led0_r = ~red_n;
endmodule
