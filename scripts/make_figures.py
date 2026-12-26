#!/usr/bin/env python3
"""Generate the figures in figures/ from the models in python/pdct and the results in
artifact/data/evidence.json and experiments/results (the moving pictures: scripts/make_hero.py and
scripts/make_animations.py).

    python3 scripts/make_figures.py              # all figures
    python3 scripts/make_figures.py sfg timing   # selected figures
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
    names = argv or list(FIGS)
    for n in names:
        fn, filename = FIGS[n]
        fn(out / filename)
        print(f"figure: {n:13s} figures/{filename}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
