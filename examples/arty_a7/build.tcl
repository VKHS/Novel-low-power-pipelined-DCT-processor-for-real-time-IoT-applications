# Bitstream for the Arty A7:
#   vivado -mode batch -source build.tcl                          # A7-35T
#   vivado -mode batch -source build.tcl -tclargs xc7a100tcsg324-1
# Reports, pdct.bit and the measured utilisation go to build/arty_a7/.
set here [file dirname [file normalize [info script]]]
set root [file normalize $here/../..]
set part [expr {[llength $argv] > 0 ? [lindex $argv 0] : "xc7a35ticsg324-1L"}]
set out  $root/build/arty_a7
file mkdir $out
read_verilog [glob $root/rtl/*.v] $root/examples/icebreaker/top.v $here/top_arty.v
read_xdc $here/arty_a7.xdc
synth_design -top top_arty -part $part -include_dirs $root/rtl
opt_design
place_design
route_design
report_utilization -hierarchical -file $out/utilization.rpt
report_timing_summary -file $out/timing.rpt
report_power -file $out/power.rpt
set_property CFGBVS VCCO [current_design]
set_property CONFIG_VOLTAGE 3.3 [current_design]
write_bitstream -force $out/pdct.bit
puts "wrote $out/pdct.bit"
