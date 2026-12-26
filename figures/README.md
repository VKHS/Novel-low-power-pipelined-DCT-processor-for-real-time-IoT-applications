# Figures

The still pictures of this repository, by subject. The moving ones are in [`animations/`](../animations/README.md).

[Architecture](#architecture) · [On the FPGA](#on-the-fpga) · [Evaluation](#evaluation) · [Model files](#model-files)

## Architecture

| | Shows | Explained in | Command: `make_figures.py …` |
|---|---|---|---|
| <a href="signal_flow_graph.png"><img src="signal_flow_graph.png" width="260" alt="The modified Loeffler flow graph of Fig. 3 of the paper, for samples that arrive in order"></a> | **signal_flow_graph.png**<br>The modified Loeffler flow graph of Fig. 3 of the paper, for samples that arrive in order | [Implementation, section 3](../docs/implementation.md#3-flow-graph) | `sfg` |
| <a href="compact_architecture.png"><img src="compact_architecture.png" width="260" alt="The compact architecture, the default of the RTL (ARCH = 1)"></a> | **compact_architecture.png**<br>The compact architecture, the default of the RTL (`ARCH = 1`) | [Implementation, section 11](../docs/implementation.md#11-compact-architecture-arch--1) | `compact` |
| <a href="compact_schedule.png"><img src="compact_schedule.png" width="260" alt="The compact architecture in detail: schedule, adder row, control store"></a> | **compact_schedule.png**<br>The compact architecture in detail: schedule, adder row, control store | [Implementation, section 11](../docs/implementation.md#11-compact-architecture-arch--1) | `schedule` |
| <a href="pipeline_architecture.png"><img src="pipeline_architecture.png" width="260" alt="The pipeline of Fig. 5 of the paper, register for register (ARCH = 0)"></a> | **pipeline_architecture.png**<br>The pipeline of Fig. 5 of the paper, register for register (`ARCH = 0`) | [Implementation, section 4](../docs/implementation.md#4-schedule-of-the-8-point-pipeline-fig-5) | `architecture` |
| <a href="word_map.svg"><img src="word_map.svg" width="260" alt="One frame, all forty words, with the clocks in which each one waits"></a> | **word_map.svg**<br>One frame, all forty words, with the clocks in which each one waits | [Clock by clock, section 1](../docs/clock_by_clock.md#1-the-schedule-on-one-page) | `words` |
| <a href="pipeline_timing.png"><img src="pipeline_timing.png" width="260" alt="Timing of the four stages: four frames back to back, and a run with input pauses"></a> | **pipeline_timing.png**<br>Timing of the four stages: four frames back to back, and a run with input pauses | [Implementation, section 4](../docs/implementation.md#4-schedule-of-the-8-point-pipeline-fig-5) | `timing` |
| <a href="rotation_unit.png"><img src="rotation_unit.png" width="260" alt="The shared rotation unit, its scale-down blocks and its angle errors"></a> | **rotation_unit.png**<br>The shared rotation unit, its scale-down blocks and its angle errors | [Implementation, section 6](../docs/implementation.md#6-rotation-unit-and-constants) | `rotation` |
| <a href="processor_2d.png"><img src="processor_2d.png" width="260" alt="The 8 × 8 processor with its memory of 64 words"></a> | **processor_2d.png**<br>The 8 × 8 processor with its memory of 64 words | [Implementation, section 7](../docs/implementation.md#7-8--8-2-d-processor) | `processor2d` |
| <a href="dct16_architecture.png"><img src="dct16_architecture.png" width="260" alt="The 16-point processor"></a> | **dct16_architecture.png**<br>The 16-point processor | [Implementation, section 8](../docs/implementation.md#8-16-point-processor) | `dct16` |

## On the FPGA

| | Shows | Explained in | Command: `make_figures.py …` |
|---|---|---|---|
| <a href="fpga_floorplan.svg"><img src="fpga_floorplan.svg" width="260" alt="Every cell of the processor at its place on the Artix-7, with the longest path"></a> | **fpga_floorplan.svg**<br>Every cell of the processor at its place on the Artix-7, with the longest path | [FPGA, section 4](../docs/fpga.md#4-placement) | `fpga_floorplan` |
| <a href="fpga_adder_bit.png"><img src="fpga_adder_bit.png" width="260" alt="One adder bit in a slice, and the seven adders of the rotation unit"></a> | **fpga_adder_bit.png**<br>One adder bit in a slice, and the seven adders of the rotation unit | [FPGA, section 3](../docs/fpga.md#3-from-verilog-to-slices) | `fpga_adder_bit` |
| <a href="fpga_budget.png"><img src="fpga_budget.png" width="260" alt="Where the time of a clock goes, LUTs by stage, share of the XC7A25T"></a> | **fpga_budget.png**<br>Where the time of a clock goes, LUTs by stage, share of the XC7A25T | [FPGA, section 2](../docs/fpga.md#2-how-much-of-it-the-processor-takes) | `fpga_budget` |

## Evaluation

| | Shows | Explained in | Command: `make_figures.py …` |
|---|---|---|---|
| <a href="evaluation_hardware.png"><img src="evaluation_hardware.png" width="260" alt="Area, clock, energy and fault coverage"></a> | **evaluation_hardware.png**<br>Area, clock, energy and fault coverage | [Evaluation, section 1](../docs/evaluation.md#1-area) | `hardware` |
| <a href="evaluation_images.png"><img src="evaluation_images.png" width="260" alt="BSD-100, JPEG and ECG"></a> | **evaluation_images.png**<br>BSD-100, JPEG and ECG | [Evaluation, section 6](../docs/evaluation.md#6-bsd-100-tables-6-and-7) | `pictures` |
| <a href="accuracy.png"><img src="accuracy.png" width="260" alt="Accuracy against word length"></a> | **accuracy.png**<br>Accuracy against word length | [Results](../docs/results.md#1-d-accuracy-against-word-length) | `accuracy` |
| <a href="photographs.png"><img src="photographs.png" width="260" alt="Twelve photographs through the processors"></a> | **photographs.png**<br>Twelve photographs through the processors | [Results](../docs/results.md#photographs) | `photos` |
| <a href="error_maps.png"><img src="error_maps.png" width="260" alt="Error maps at W = 8 and W = 12"></a> | **error_maps.png**<br>Error maps at W = 8 and W = 12 | [Results](../docs/results.md#photographs) | `errors` |
| <a href="resolution_ladder.png"><img src="resolution_ladder.png" width="260" alt="The same scenes from QCIF to 1080p"></a> | **resolution_ladder.png**<br>The same scenes from QCIF to 1080p | [Results](../docs/results.md#resolution-ladder) | `ladder` |
| <a href="zonal_compression.png"><img src="zonal_compression.png" width="260" alt="Zonal compression from the coefficients of the processor"></a> | **zonal_compression.png**<br>Zonal compression from the coefficients of the processor | [Results](../docs/results.md#zonal-compression) | `compression` |
| <a href="switching_activity.png"><img src="switching_activity.png" width="260" alt="Switching activity and registers by stage"></a> | **switching_activity.png**<br>Switching activity and registers by stage | [Results](../docs/results.md#implementation) | `activity` |
| <a href="verification_flow.png"><img src="verification_flow.png" width="260" alt="How all implementations are checked against the same vectors"></a> | **verification_flow.png**<br>How all implementations are checked against the same vectors | [Results](../docs/results.md#verification) | `verification` |

## Model files

| | Shows | Explained in | Command: `make_figures.py …` |
|---|---|---|---|
| <a href="model_files.png"><img src="model_files.png" width="260" alt="How the ONNX and HDF5 files are made and checked"></a> | **model_files.png**<br>How the ONNX and HDF5 files are made and checked | [Model files](../docs/models.md) | `modelfiles` |
| <a href="onnx_functions.png"><img src="onnx_functions.png" width="260" alt="Interface of the ONNX graphs and the rounding rules as functions"></a> | **onnx_functions.png**<br>Interface of the ONNX graphs and the rounding rules as functions | [Model files](../docs/models.md#21-interface) | `onnxfunctions` |
| <a href="onnx_graph_dct8.png"><img src="onnx_graph_dct8.png" width="260" alt="Every node of the 8-point graph"></a> | **onnx_graph_dct8.png**<br>Every node of the 8-point graph | [Model files](../docs/models.md#22-from-the-python-model-to-the-graph) | `onnx8` |
| <a href="onnx_scopes.png"><img src="onnx_scopes.png" width="260" alt="Nodes of the 16-point graph by scope"></a> | **onnx_scopes.png**<br>Nodes of the 16-point graph by scope | [Model files](../docs/models.md#22-from-the-python-model-to-the-graph) | `onnxscopes` |
| <a href="effective_transform.png"><img src="effective_transform.png" width="260" alt="The linear map that the constants realise"></a> | **effective_transform.png**<br>The linear map that the constants realise | [Model files](../docs/models.md#4-the-effective-transform) | `effective` |

`social_preview.png` is the card that GitHub shows for a link to this repository; `scripts/make_hero.py` draws it. All figures again: `make figures`. Colours: `scripts/figs/style.py` (charts and diagrams) and `scripts/figs/colors.py` (floorplan, word map and animations).
