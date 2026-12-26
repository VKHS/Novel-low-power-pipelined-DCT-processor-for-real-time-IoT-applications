#!/usr/bin/env bash
# Smoke test: everything that the tools installed on this machine can run.
#   bash scripts/smoke_test.sh quick    a few seconds: models, RTL, stream wrapper, self-test, two demos
#   bash scripts/smoke_test.sh          the whole chain:
#       Python tests -> generated files, vectors, reports -> model files (ONNX, HDF5) -> HLS C simulation (g++)
#       -> RTL simulation (Icarus Verilog) -> lint (Verilator) -> MATLAB/Octave -> results page (Node)
#       -> demos -> short experiments -> board examples (Yosys, nextpnr) -> cocotb
# Missing tools are reported and skipped; any failing check makes the script fail.
set -u
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
export PYTHONPATH="$PWD/python${PYTHONPATH:+:$PYTHONPATH}"
pass=(); fail=(); skip=()
have() { command -v "$1" >/dev/null 2>&1; }

run() {   # name, command...
    local name=$1 t=$SECONDS; shift
    echo "=== $name"
    "$@"
    local r=$?
    case $r in
        0)  pass+=("$name ($((SECONDS - t)) s)") ;;
        77) skip+=("$name (a tool or data set is missing)") ;;
        *)  fail+=("$name") ;;
    esac
}

finish() {
    echo
    for s in "${pass[@]+"${pass[@]}"}"; do echo "PASS  $s"; done
    for s in "${skip[@]+"${skip[@]}"}"; do echo "SKIP  $s"; done
    for s in "${fail[@]+"${fail[@]}"}"; do echo "FAIL  $s"; done
    if [ ${#fail[@]} -eq 0 ]; then echo "smoke test passed"; exit 0; fi
    echo "smoke test FAILED"; exit 1
}

if [ "${1:-}" = quick ]; then
    run "python: models, flow graph, both architectures, generated files" "$PY" -m pytest -q python/tests/test_core8.py python/tests/test_compact8.py \
        python/tests/test_flowgraph.py python/tests/test_generated.py
    if have iverilog; then run "rtl: processors, stream wrapper, self-test" "$PY" scripts/run_rtl.py --quick; else skip+=("rtl (Icarus Verilog not installed)"); fi
    run "demos: one frame, JPEG files" "$PY" demo/run_all.py 1 3
    finish
fi

run "python: unit tests, generated files, vectors, reports, build record" "$PY" -m pytest -q python/tests
if "$PY" -c "import sys; sys.path.insert(0, 'scripts'); from modelfiles import hdf5; sys.exit(0 if hdf5.available() else 1)" 2>/dev/null; then
    run "models: ONNX graphs and HDF5 files equal a rebuild, every vector set through the graphs" \
        "$PY" scripts/make_models.py --check
else
    skip+=("models check (HDF5 C library not installed: libhdf5 or h5py)")
fi
if have "${CXX:-g++}"; then
    run "hls: C simulation of every vector set" "$PY" scripts/run_hls_csim.py
else
    skip+=("hls (no C++ compiler)")
fi
if have iverilog; then
    run "rtl: every streamed vector set, both architectures, stream wrapper, self-test" "$PY" scripts/run_rtl.py
else
    skip+=("rtl (Icarus Verilog not installed)")
fi
if have verilator; then
    run "rtl: lint" "$PY" scripts/lint_rtl.py
else
    skip+=("rtl lint (Verilator not installed)")
fi
if have octave; then
    run "matlab: run_tests (Octave)" octave --no-gui --eval "addpath('matlab'); run_tests"
elif have matlab; then
    run "matlab: run_tests" matlab -batch "addpath('matlab'); run_tests"
else
    skip+=("matlab (neither Octave nor MATLAB installed)")
fi
if have node; then
    run "results page: page model, digests, build record" node artifact/tests/selfcheck.js
else
    skip+=("results page (Node.js not installed)")
fi
run "demos" "$PY" demo/run_all.py
run "experiments, short versions" "$PY" experiments/run_all.py --quick
if have yosys && have nextpnr-ice40 && have icepack && have iverilog; then
    run "board example: bitstream, simulation of the design and of the bitstream" make -s -C examples/icebreaker all sim bitsim
else
    skip+=("board example (Yosys, nextpnr-ice40, icestorm)")
fi
if have yosys && have iverilog; then
    run "board example, Artix-7: simulation of the design and of its netlist" make -s -C examples/arty_a7 sim netsim
else
    skip+=("board example, Artix-7 (Yosys, Icarus Verilog)")
fi
if have iverilog && "$PY" -c "import cocotb" 2>/dev/null; then
    run "cocotb example" "$PY" -m pytest -q examples/cocotb
else
    skip+=("cocotb example (cocotb not installed)")
fi
finish
