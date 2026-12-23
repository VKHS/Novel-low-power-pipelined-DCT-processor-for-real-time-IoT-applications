// ============================================================================
// s = d + e + c, two's complement on N bits.
//   d   direct operand: a register, an adder output or 0 -- it feeds the carry
//       multiplexers (input DI of the CARRY4 cells of a 7-series device)
//   e   any function that fits, together with d, into one LUT6 per bit
//   c   carry in
// The sum is written as a subtraction, d - ~e - ~c, because synthesis tools
// keep the operand order of a subtraction but may swap the operands of an
// addition; with d and e swapped the logic in front of e needs its own LUT and
// the adder takes two LUTs per bit instead of one.
// ============================================================================
module pdct_add #(
    parameter N = 8
) (
    input  wire signed [N-1:0] d,
    input  wire signed [N-1:0] e,
    input  wire                c,
    output wire signed [N-1:0] s
);
    wire unused;
    assign {s, unused} = {d, 1'b0} - {~e, ~c};
endmodule
