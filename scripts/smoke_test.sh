#!/usr/bin/env bash
# Smoke test: everything that the tools installed on this machine can run.
#   Python tests -> generated files and vectors -> model files (ONNX, HDF5) -> HLS C simulation (g++)
#   -> RTL simulation (Icarus Verilog) -> MATLAB/Octave -> results page (Node)
# Missing tools are reported and skipped; any failing check makes the script fail.
set -u
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
export PYTHONPATH="$PWD/python${PYTHONPATH:+:$PYTHONPATH}"
pass=(); fail=(); skip=()

run() {   # name, command...
    local name=$1; shift
    echo "=== $name"
    if "$@"; then pass+=("$name"); else fail+=("$name"); fi
}

run "python: unit tests, generated files, vectors, build record" "$PY" -m pytest -q python/tests
run "python: report equals docs/results.md" bash -c "$PY scripts/report.py | diff -q - docs/results.md"
if "$PY" -c "import sys; sys.path.insert(0, 'scripts'); from modelfiles import hdf5; sys.exit(0 if hdf5.available() else 1)" 2>/dev/null; then
    run "models: ONNX graphs and HDF5 files equal a rebuild, every vector set through the graphs" \
        "$PY" scripts/make_models.py --check
else
    skip+=("models check (HDF5 C library not installed: libhdf5 or h5py)")
fi
if command -v "${CXX:-g++}" >/dev/null; then
    run "hls: C simulation of every vector set" "$PY" scripts/run_hls_csim.py
else
    skip+=("hls (no C++ compiler)")
fi
if command -v iverilog >/dev/null; then
    run "rtl: Icarus simulation of every streamed vector set" "$PY" scripts/run_rtl.py
else
    skip+=("rtl (Icarus Verilog not installed)")
fi
if command -v octave >/dev/null; then
    run "matlab: run_tests (Octave)" octave --no-gui --eval "addpath('matlab'); run_tests"
elif command -v matlab >/dev/null; then
    run "matlab: run_tests" matlab -batch "addpath('matlab'); run_tests"
else
    skip+=("matlab (neither Octave nor MATLAB installed)")
fi
if command -v node >/dev/null; then
    run "results page: page model, digests, build record" node artifact/tests/selfcheck.js
else
    skip+=("results page (Node.js not installed)")
fi

echo
for s in "${pass[@]}"; do echo "PASS  $s"; done
for s in "${skip[@]+"${skip[@]}"}"; do echo "SKIP  $s"; done
for s in "${fail[@]+"${fail[@]}"}"; do echo "FAIL  $s"; done
[ ${#fail[@]} -eq 0 ]
