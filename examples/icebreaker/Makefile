# iCEBreaker (iCE40 UP5K) with open tools: apt install yosys nextpnr-ice40 fpga-icestorm iverilog
#   make          bitstream build/icebreaker/pdct.bin, area and clock
#   make prog     load it into the board
#   make sim      simulation of the design: UART text and LEDs, with and without a fault
#   make bitsim   the same for the logic decoded from the finished bitstream
RTL   := $(sort $(wildcard ../../rtl/*.v))
BUILD ?= ../../build/icebreaker
W     ?= 8
PIPE  ?= 0

all: $(BUILD)/pdct.bin

$(BUILD)/pdct.json: top.v $(RTL)
	@mkdir -p $(BUILD)
	yosys -q -p "read_verilog $^; chparam -set W $(W) -set PIPE $(PIPE) top; synth_ice40 -abc9 -device u -top top -json $@" 2>&1 | grep -v "Replacing memory" || true
	@test -s $@

$(BUILD)/pdct.asc: $(BUILD)/pdct.json icebreaker.pcf
	nextpnr-ice40 -q --up5k --package sg48 --pcf icebreaker.pcf --json $< --asc $@ --log $(BUILD)/pnr.log 2>/dev/null
	@grep -m1 "ICESTORM_LC:" $(BUILD)/pnr.log; grep "Max frequency" $(BUILD)/pnr.log | tail -1

$(BUILD)/pdct.bin: $(BUILD)/pdct.asc
	icepack $< $@

prog: $(BUILD)/pdct.bin
	iceprog $<

sim:
	@mkdir -p $(BUILD)
	iverilog -g2005 -s tb_top -o $(BUILD)/tb.vvp tb_top.v top.v $(RTL)
	vvp -n $(BUILD)/tb.vvp | tee $(BUILD)/sim.log; grep -q ^PASS $(BUILD)/sim.log
	iverilog -g2005 -s tb_top -P tb_top.FAULT=1 -o $(BUILD)/tbf.vvp tb_top.v top.v $(RTL)
	vvp -n $(BUILD)/tbf.vvp | tee $(BUILD)/simf.log; grep -q ^PASS $(BUILD)/simf.log

bitsim: $(BUILD)/pdct.asc
	icebox_vlog -n chip -p icebreaker.pcf $< 2>/dev/null | sed -E 's/^wire (CLK|BTN_N|LEDR_N|LEDG_N|TX);$$//' > $(BUILD)/chip.v
	iverilog -g2005 -D BITSTREAM -s tb_top -o $(BUILD)/tbb.vvp tb_top.v $(BUILD)/chip.v
	vvp -n $(BUILD)/tbb.vvp | tee $(BUILD)/simb.log; grep -q ^PASS $(BUILD)/simb.log

clean:
	rm -rf $(BUILD)

.PHONY: all prog sim bitsim clean
