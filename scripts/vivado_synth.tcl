# ============================================================================
# vivado_synth.tcl -- out-of-context synthesis and implementation of the RTL
# ----------------------------------------------------------------------------
#   vivado -mode batch -source scripts/vivado_synth.tcl
#   vivado -mode batch -source scripts/vivado_synth.tcl -tclargs pdct8_core 8 0 3.9 1 4
#   vivado -mode batch -source scripts/vivado_synth.tcl -tclargs pdct8_2d 12 0 4.0 1 4
# Arguments (all optional, in this order):
#   top      pdct8_core | pdct8_2d
#   W        word length
#   MODE     0 the paper's constants, 1 the fine constants
#   period   clock period in ns
#   ARCH     1 compact architecture, 0 the pipeline as drawn in Fig. 5
#   PIPE     0 ... 4, extra register levels of the compact architecture
# The defaults are the configuration of Table 3 of the paper: 8-point, WL = 8,
# 3.9 ns (256 MHz), compact architecture, PIPE 0.
# Part: Artix-7 XC7A25T (the device of the paper).
# The utilisation, timing and power reports (default switching activity) and a
# summary in the format of artifact/data/fpga_measured.json go to
# build/vivado_<top>_w<W>_m<MODE>_a<ARCH>_p<PIPE>/.
# ============================================================================
set root   [file dirname [file dirname [file normalize [info script]]]]
set defaults {pdct8_core 8 0 3.9 1 0}
foreach name {top w mode period arch pipe} i {0 1 2 3 4 5} {
    set $name [expr {[llength $argv] > $i ? [lindex $argv $i] : [lindex $defaults $i]}]
}
set part xc7a25tcsg325-1
set out  $root/build/vivado_${top}_w${w}_m${mode}_a${arch}_p${pipe}
file mkdir $out

read_verilog [glob $root/rtl/*.v]
synth_design -top $top -part $part -include_dirs $root/rtl -mode out_of_context \
    -generic W=$w -generic MODE=$mode -generic ARCH=$arch -generic PIPE=$pipe
create_clock -name clk -period $period [get_ports clk]
opt_design
place_design
route_design
report_utilization    -file $out/utilization.rpt
report_timing_summary -file $out/timing.rpt
report_power          -file $out/power.rpt

# ---- summary: one row of the FPGA table of the results page
proc field {file pattern} {
    set f [open $file]; set text [read $f]; close $f
    if {[regexp $pattern $text -> v]} { return $v }
    return null
}
set wns   [get_property SLACK [lindex [get_timing_paths -setup -max_paths 1] 0]]
set lut   [field $out/utilization.rpt {\|\s*Slice LUTs\*?\s*\|\s*([0-9]+)}]
set ff    [field $out/utilization.rpt {\|\s*Slice Registers\s*\|\s*([0-9]+)}]
set slice [field $out/utilization.rpt {\|\s*Slice\s*\|\s*([0-9]+)}]
set dsp   [field $out/utilization.rpt {\|\s*DSPs\s*\|\s*([0-9]+)}]
set watts [field $out/power.rpt {Total On-Chip Power \(W\)\s*\|\s*([0-9.]+)}]
set mw    [expr {$watts eq "null" ? "null" : 1000.0 * $watts}]
set f [open $out/fpga_measured.json w]
puts $f "{"
puts $f "  \"device\": \"Artix-7 XC7A25T\","
puts $f "  \"tool\": \"Vivado [version -short]\","
puts $f "  \"config\": \"$top W=$w MODE=$mode ARCH=$arch PIPE=$pipe, $period ns clock, out of context\","
puts $f "  \"wl\": $w,"
puts $f "  \"lut\": $lut,"
puts $f "  \"ff\": $ff,"
puts $f "  \"slices\": $slice,"
puts $f "  \"dsp\": $dsp,"
puts $f "  \"fmax_mhz\": [format %.1f [expr {1000.0 / ($period - $wns)}]],"
puts $f "  \"power_mw\": $mw"
puts $f "}"
close $f
puts "reports and fpga_measured.json written to $out"
