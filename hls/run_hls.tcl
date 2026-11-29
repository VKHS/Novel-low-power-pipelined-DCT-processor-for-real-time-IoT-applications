# ============================================================================
# run_hls.tcl -- Vitis HLS flow: C simulation, synthesis, IP export
# ----------------------------------------------------------------------------
#   vitis_hls -f hls/run_hls.tcl                                        # pdct8_top
#   vitis_hls -f hls/run_hls.tcl -tclargs pdct2d_top
#   vitis_hls -f hls/run_hls.tcl -tclargs pdct16_top xc7a25tcsg325-1 5.0
# Default target: Artix-7 XC7A25T (the device of the paper), 3.9 ns (256 MHz).
# Word length and constant set: the macros PDCT_W (default 12) and PDCT_MODE
# (0 the paper's constants, 1 the fine constants), passed below with -D; they
# must match the vector set the C test bench reads.
# ============================================================================
set here   [file dirname [file normalize [info script]]]
set root   [file dirname $here]
set top    pdct8_top
set part   xc7a25tcsg325-1
set period 3.9
if {[info exists argv]} {
    if {[llength $argv] >= 1} { set top    [lindex $argv 0] }
    if {[llength $argv] >= 2} { set part   [lindex $argv 1] }
    if {[llength $argv] >= 3} { set period [lindex $argv 2] }
}
# vector set used by the C simulation, and its macros
switch $top {
    pdct2d_top { set set d2_paper_w12;  set defs "-DPDCT_W=12 -DPDCT_MODE=0 -DPDCT_2D"; set tb tb_pdct_stream.cpp; set extra 110 }
    pdct16_top { set set p16_paper_w12; set defs "-DPDCT_W=12 -DPDCT_MODE=0";            set tb tb_pdct16.cpp;       set extra "" }
    default    { set set p8_paper_w12;  set defs "-DPDCT_W=12 -DPDCT_MODE=0";            set tb tb_pdct_stream.cpp;  set extra 23 }
}
set cflags "-I$root/hls/src $defs"

open_project -reset build_hls_$top
set_top $top
add_files $root/hls/src/pdct_top.cpp -cflags $cflags
add_files -tb $root/hls/tb/$tb -cflags "$cflags -I$root/hls/tb"
open_solution -reset sol1 -flow_target vivado
set_part $part
create_clock -period $period -name default

csim_design -argv "$root/vectors $set $extra"
csynth_design
export_design -format ip_catalog
exit
