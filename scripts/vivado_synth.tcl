# ============================================================================
# vivado_synth.tcl -- out-of-context synthesis and implementation of the RTL
# ----------------------------------------------------------------------------
#   vivado -mode batch -source scripts/vivado_synth.tcl
#   vivado -mode batch -source scripts/vivado_synth.tcl -tclargs pdct8_core 8 0 3.9
#   vivado -mode batch -source scripts/vivado_synth.tcl -tclargs pdct8_2d 12 0 5.0
# Arguments: top (pdct8_core | pdct8_2d), W, MODE (0 the paper's constants,
# 1 the fine constants), clock period in ns.  The defaults are the configuration
# of Table 3 of the paper: 8-point, WL = 8, 3.9 ns (256 MHz).
# Part: Artix-7 XC7A25T (the device of the paper).
# Reports (utilisation, timing, power with the default switching activity) go
# to build/vivado_<top>_w<W>_m<MODE>/.
# ============================================================================
set root   [file dirname [file dirname [file normalize [info script]]]]
set top    pdct8_core
set w      8
set mode   0
set period 3.9
if {[llength $argv] >= 1} { set top    [lindex $argv 0] }
if {[llength $argv] >= 2} { set w      [lindex $argv 1] }
if {[llength $argv] >= 3} { set mode   [lindex $argv 2] }
if {[llength $argv] >= 4} { set period [lindex $argv 3] }
set part xc7a25tcsg325-1
set out  $root/build/vivado_${top}_w${w}_m${mode}
file mkdir $out

read_verilog [glob $root/rtl/*.v]
synth_design -top $top -part $part -include_dirs $root/rtl -mode out_of_context \
    -generic W=$w -generic MODE=$mode
create_clock -name clk -period $period [get_ports clk]
opt_design
place_design
route_design
report_utilization    -file $out/utilization.rpt
report_timing_summary -file $out/timing.rpt
report_power          -file $out/power.rpt
puts "reports written to $out"
