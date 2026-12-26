#!/usr/bin/env python3
"""Generate the figures in figures/ from the models in python/pdct and the results in
artifact/data/evidence.json and experiments/results (the moving pictures: scripts/make_animations.py
and scripts/make_hero.py).

    python3 scripts/make_figures.py              # all figures and the index figures/README.md
    python3 scripts/make_figures.py sfg timing   # selected figures
    python3 scripts/make_figures.py --index      # only the index
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "scripts"))

from figs import style  # noqa: E402

FIGS = {}

#: the index: group -> (name of the figure, what it shows, section that explains it)
GROUPS = [
    ("Architecture", [
        ("sfg", "The modified Loeffler flow graph of Fig. 3 of the paper, for samples that arrive in order", "implementation.md#3-flow-graph"),
        ("compact", "The compact architecture, the default of the RTL (`ARCH = 1`)", "implementation.md#11-compact-architecture-arch--1"),
        ("schedule", "The compact architecture in detail: schedule, adder row, control store", "implementation.md#11-compact-architecture-arch--1"),
        ("architecture", "The pipeline of Fig. 5 of the paper, register for register (`ARCH = 0`)", "implementation.md#4-schedule-of-the-8-point-pipeline-fig-5"),
        ("words", "One frame, all forty words, with the clocks in which each one waits", "clock_by_clock.md#1-the-schedule-on-one-page"),
        ("timing", "Timing of the four stages: four frames back to back, and a run with input pauses", "implementation.md#4-schedule-of-the-8-point-pipeline-fig-5"),
        ("rotation", "The shared rotation unit, its scale-down blocks and its angle errors", "implementation.md#6-rotation-unit-and-constants"),
        ("processor2d", "The 8 × 8 processor with its memory of 64 words", "implementation.md#7-8--8-2-d-processor"),
        ("dct16", "The 16-point processor", "implementation.md#8-16-point-processor")]),
    ("On the FPGA", [
        ("fpga_floorplan", "Every cell of the processor at its place on the Artix-7, with the longest path", "fpga.md#4-placement"),
        ("fpga_adder_bit", "One adder bit in a slice, and the seven adders of the rotation unit", "fpga.md#3-from-verilog-to-slices"),
        ("fpga_budget", "Where the time of a clock goes, LUTs by stage, share of the XC7A25T", "fpga.md#2-how-much-of-it-the-processor-takes")]),
    ("Evaluation", [
        ("hardware", "Area, clock, energy and fault coverage", "evaluation.md#1-area"),
        ("pictures", "BSD-100, JPEG and ECG", "evaluation.md#6-bsd-100-tables-6-and-7"),
        ("accuracy", "Accuracy against word length", "results.md#1-d-accuracy-against-word-length"),
        ("photos", "Twelve photographs through the processors", "results.md#photographs"),
        ("errors", "Error maps at W = 8 and W = 12", "results.md#photographs"),
        ("ladder", "The same scenes from QCIF to 1080p", "results.md#resolution-ladder"),
        ("compression", "Zonal compression from the coefficients of the processor", "results.md#zonal-compression"),
        ("activity", "Switching activity and registers by stage", "results.md#implementation"),
        ("verification", "How all implementations are checked against the same vectors", "results.md#verification")]),
    ("Model files", [
        ("modelfiles", "How the ONNX and HDF5 files are made and checked", "models.md"),
        ("onnxfunctions", "Interface of the ONNX graphs and the rounding rules as functions", "models.md#21-interface"),
        ("onnx8", "Every node of the 8-point graph", "models.md#22-from-the-python-model-to-the-graph"),
        ("onnxscopes", "Nodes of the 16-point graph by scope", "models.md#22-from-the-python-model-to-the-graph"),
        ("effective", "The linear map that the constants realise", "models.md#4-the-effective-transform")]),
]
CHAPTER = {"implementation": "Implementation", "clock_by_clock": "Clock by clock", "fpga": "FPGA", "evaluation": "Evaluation", "results": "Results", "models": "Model files"}


def index() -> str:
    """figures/README.md: every figure with what it shows, the section that explains it and the command that draws it."""
    def place(ref: str) -> str:
        doc, _, sec = ref.partition(".md#")
        n = sec.split("-")[0]
        return f"[{CHAPTER[doc.removesuffix('.md')]}{f', section {n}' if n.isdigit() and doc not in ('results', 'models') else ''}](../docs/{ref})"
    s = ["# Figures", "", "The still pictures of this repository, by subject. The moving ones are in [`animations/`](../animations/README.md).", ""]
    s += [" · ".join(f"[{g}](#{g.lower().replace(' ', '-')})" for g, _ in GROUPS), ""]
    for group, rows in GROUPS:
        s += [f"## {group}", "", "| | Shows | Explained in | Command: `make_figures.py …` |", "|---|---|---|---|"]
        for name, what, ref in rows:
            f = FIGS[name][1]
            s.append(f'| <a href="{f}"><img src="{f}" width="260" alt="{what.replace("`", "")}"></a> | **{f}**<br>{what} | {place(ref)} | `{name}` |')
        s.append("")
    s += ["`social_preview.png` is the card that GitHub shows for a link to this repository; `scripts/make_hero.py` draws it. "
          "All figures again: `make figures`. Colours: `scripts/figs/style.py` (charts and diagrams) and `scripts/figs/colors.py` (floorplan, word map and animations)."]
    return "\n".join(s) + "\n"


def register(name, filename):
    def deco(fn):
        FIGS[name] = (fn, filename)
        return fn
    return deco


def evidence() -> dict:
    return json.loads((ROOT / "artifact" / "data" / "evidence.json").read_text(encoding="utf-8"))


@register("sfg", "signal_flow_graph.png")
def _sfg(path):
    from figs import sfg
    sfg.draw(path)


@register("architecture", "pipeline_architecture.png")
def _arch(path):
    from figs import diagrams
    diagrams.architecture(path)


@register("compact", "compact_architecture.png")
def _compact(path):
    from figs import compact
    compact.architecture(path)


@register("schedule", "compact_schedule.png")
def _schedule(path):
    from figs import compact
    compact.schedule(path)


@register("hardware", "evaluation_hardware.png")
def _hardware(path):
    from figs import evaluation
    evaluation.hardware(path)


@register("pictures", "evaluation_images.png")
def _pictures(path):
    from figs import evaluation
    evaluation.pictures(path)


@register("rotation", "rotation_unit.png")
def _rot(path):
    from figs import diagrams
    diagrams.rotation_unit(path, evidence())


@register("timing", "pipeline_timing.png")
def _timing(path):
    from figs import timing
    timing.draw(path, evidence())


@register("processor2d", "processor_2d.png")
def _p2d(path):
    from figs import diagrams
    diagrams.processor_2d(path)


@register("dct16", "dct16_architecture.png")
def _d16(path):
    from figs import diagrams
    diagrams.dct16(path, evidence())


@register("accuracy", "accuracy.png")
def _acc(path):
    from figs import charts
    charts.accuracy(path, evidence())


@register("photos", "photographs.png")
def _photos(path):
    from figs import charts
    charts.photographs(path, evidence())


@register("errors", "error_maps.png")
def _errors(path):
    from figs import charts
    charts.error_maps(path)


@register("ladder", "resolution_ladder.png")
def _ladder(path):
    from figs import charts
    charts.ladder(path, evidence())


@register("compression", "zonal_compression.png")
def _comp(path):
    from figs import charts
    charts.compression(path, evidence())


@register("activity", "switching_activity.png")
def _activity(path):
    from figs import charts
    charts.activity(path, evidence())


@register("onnx8", "onnx_graph_dct8.png")
def _onnx8(path):
    from figs import modelfiles
    modelfiles.onnx_graph(path)


@register("onnxfunctions", "onnx_functions.png")
def _onnxfunctions(path):
    from figs import modelfiles
    modelfiles.onnx_functions(path)


@register("onnxscopes", "onnx_scopes.png")
def _onnxscopes(path):
    from figs import modelfiles
    modelfiles.onnx_scopes(path)


@register("modelfiles", "model_files.png")
def _modelfiles(path):
    from figs import modelfiles
    modelfiles.model_files(path)


@register("effective", "effective_transform.png")
def _effective(path):
    from figs import modelfiles
    modelfiles.effective(path)


@register("verification", "verification_flow.png")
def _ver(path):
    from figs import diagrams
    diagrams.verification(path, evidence())


@register("words", "word_map.svg")
def _words(path):
    from figs import flow8
    from make_animations import FRAMES
    flow8.word_map(FRAMES[0], path)


@register("fpga_floorplan", "fpga_floorplan.svg")
def _fpga_floorplan(path):
    from figs import fpga
    fpga.floorplan(path)


@register("fpga_budget", "fpga_budget.png")
def _fpga_budget(path):
    from figs import fpga
    fpga.budget(path)


@register("fpga_adder_bit", "fpga_adder_bit.png")
def _fpga_adder(path):
    from figs import fpga
    fpga.adder_bit(path)


def main(argv) -> int:
    style.setup()
    out = ROOT / "figures"
    out.mkdir(exist_ok=True)
    names = [] if argv == ["--index"] else argv or list(FIGS)
    for n in names:
        fn, filename = FIGS[n]
        fn(out / filename)
        print(f"figure: {n:13s} figures/{filename}")
    (out / "README.md").write_text(index(), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
