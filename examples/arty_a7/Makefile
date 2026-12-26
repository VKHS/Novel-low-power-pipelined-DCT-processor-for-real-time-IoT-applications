# Self-test on the Arty A7-35T (Artix-7 XC7A35T)
#   make vivado   bitstream build/arty_a7/pdct.bit with Vivado
#   make          area, clock and routed design (FASM) with Yosys and nextpnr-himbaechel
#   make sim      simulation of the Verilog: serial text and LEDs
#   make netsim   the same for the netlist of Artix-7 cells
RTL   := $(sort $(wildcard ../../rtl/*.v))
SRC   := $(RTL) ../icebreaker/top.v top_arty.v
BUILD ?= ../../build/arty_a7
PIPE  ?= 4
NEXTPNR_HIMBAECHEL ?= nextpnr-himbaechel
CELLS := $(dir $(shell command -v yosys))../share/yosys/xilinx/cells_sim.v

all: $(BUILD)/pdct.fasm

$(BUILD)/pdct.json: $(SRC)
	@mkdir -p $(BUILD)
	yosys -q -p "read_verilog $^; chparam -set PIPE $(PIPE) top_arty; synth_xilinx -family xc7 -flatten -top top_arty; tee -q -o $(BUILD)/cells.txt stat; write_json $@; write_verilog -noattr $(BUILD)/netlist.v" 2>&1 | grep -v "Replacing memory" || true
	@test -s $@
	@grep -E "LUT[1-6]|FD[RS]E|CARRY4" $(BUILD)/cells.txt

$(BUILD)/pdct.fasm: $(BUILD)/pdct.json arty_a7.xdc
	$(NEXTPNR_HIMBAECHEL) --device xc7a35tcsg324-1 -o xdc=arty_a7.xdc -o fasm=$@ --json $< --router router2 --log $(BUILD)/pnr.log > /dev/null 2>&1
	@grep "Max frequency" $(BUILD)/pnr.log | tail -1

vivado:
	vivado -mode batch -source build.tcl

sim:
	@mkdir -p $(BUILD)
	iverilog -g2005 -s tb_arty -o $(BUILD)/tb.vvp tb_arty.v $(SRC)
	vvp -n $(BUILD)/tb.vvp | tee $(BUILD)/sim.log; grep -q ^PASS $(BUILD)/sim.log

netsim: $(BUILD)/pdct.json
	iverilog -g2012 -D NETLIST -s tb_arty -o $(BUILD)/tbn.vvp tb_arty.v $(BUILD)/netlist.v $(CELLS)
	vvp -n $(BUILD)/tbn.vvp | tee $(BUILD)/netsim.log; grep -q ^PASS $(BUILD)/netsim.log

clean:
	rm -rf $(BUILD)

.PHONY: all vivado sim netsim clean
