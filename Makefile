# Common tasks.  Python 3.10+ with the packages of python/pyproject.toml.
PY ?= python3
export PYTHONPATH := $(CURDIR)/python

.PHONY: all test smoke quick emit vectors rtl lint hls matlab demos experiments experiments-quick board cocotb figures hero models models-check report artifact check selfcheck clean

all: test

test:                     ## unit tests, generated files, vectors, build record
	$(PY) -m pytest -q python/tests

quick:                    ## a few seconds: models, RTL, stream wrapper, self-test, two demos
	bash scripts/smoke_test.sh quick

smoke:                    ## everything the installed tools can run
	bash scripts/smoke_test.sh

emit:                     ## regenerate the Verilog, HLS and MATLAB files that come from python/pdct
	$(PY) -m pdct emit

vectors:                  ## regenerate the golden vectors
	$(PY) -m pdct vectors

rtl:                      ## Icarus Verilog: every streamed vector set, stream wrapper, on-chip self-test
	$(PY) scripts/run_rtl.py

lint:                     ## Verilator, every top module and parameter set, warnings are errors
	$(PY) scripts/lint_rtl.py

hls:                      ## HLS C simulation against every vector set
	$(PY) scripts/run_hls_csim.py

matlab:                   ## MATLAB / Octave against every vector set
	octave --no-gui --eval "addpath('matlab'); run_tests"

demos:                    ## the eight self-checking demos, output in demo/out/
	$(PY) demo/run_all.py

experiments-quick:        ## short versions of the experiments, nothing is written
	$(PY) experiments/run_all.py --quick

experiments:              ## all experiments; rewrites experiments/results and docs/evaluation.md
	$(PY) experiments/run_all.py
	$(PY) scripts/report_evaluation.py > docs/evaluation.md

board:                    ## bitstream of the iCEBreaker example, and its simulation
	$(MAKE) -C examples/icebreaker all sim bitsim

cocotb:                   ## the Verilog driven from Python
	$(PY) -m pytest -q examples/cocotb

figures:                  ## figures/*.png from the models and the build record
	$(PY) scripts/make_figures.py

hero:                     ## the moving picture of the README and the preview card
	$(PY) scripts/make_hero.py

models:                   ## ONNX graphs and HDF5 files of every processor (models/), with models/README.md
	$(PY) scripts/make_models.py

models-check:             ## the model files equal a rebuild; every vector set through the ONNX graphs
	$(PY) scripts/make_models.py --check

report:                   ## docs/results.md from the build record, docs/evaluation.md from the experiments
	$(PY) scripts/report.py > docs/results.md
	$(PY) scripts/report_evaluation.py > docs/evaluation.md

artifact:                 ## recompute the build record and the results page
	$(PY) scripts/make_artifact.py

check:                    ## recompute everything and compare with what is committed
	$(PY) scripts/make_artifact.py --check
	$(PY) scripts/report.py | diff -q - docs/results.md
	$(PY) scripts/report_evaluation.py | diff -q - docs/evaluation.md

selfcheck:                ## the results page without a browser
	node artifact/tests/selfcheck.js

clean:
	rm -rf build .pytest_cache python/.pytest_cache python/*.egg-info
