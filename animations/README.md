# Animations

The processor at work, drawn from the models and the netlist of this repository. All numbers and positions are computed; nothing is drawn by hand.

| | Animation | Length | Files |
|---:|---|---:|---|
| 1 | [The pipeline, clock by clock](#1-the-pipeline-clock-by-clock) | 32 s | [SVG](01_pipeline.svg) (397 kB) · [MP4](01_pipeline.mp4) (2.4 MB) · [GIF](01_pipeline.gif) (2.7 MB) |
| 2 | [An 8 × 8 block, clock by clock](#2-an-8--8-block-clock-by-clock) | 29 s | [SVG](02_block_8x8.svg) (338 kB) · [MP4](02_block_8x8.mp4) (1.2 MB) · [GIF](02_block_8x8.gif) (1.2 MB) |
| 3 | [On the Artix-7, clock by clock](#3-on-the-artix-7-clock-by-clock) | 32 s | [SVG](03_artix7.svg) (524 kB) · [MP4](03_artix7.mp4) (1.6 MB) · [GIF](03_artix7.gif) (5.0 MB) |
| 4 | [A photograph through the Verilog](#4-a-photograph-through-the-verilog) | 9 s | [MP4](04_photograph.mp4) (414 kB) · [GIF](04_photograph.gif) (593 kB) |

**Which file for what:** SVG for web pages and Markdown (sharp at every size, runs without a script), MP4 for slides and talks, GIF where neither plays. Free to use under the [MIT license](../LICENSE); in a talk or a text please cite [the paper](../README.md#citation).

## 1. The pipeline, clock by clock

![The pipeline, clock by clock](01_pipeline.svg)

Three frames of eight pixels in the 8-point processor. Each card is a word in a register: its bars show how the eight samples enter it, its number is its value. The words meet in one adder pair per stage and turn in one rotation unit; after the last stage the bars are the cosines of the DCT.

* Files: [SVG](01_pipeline.svg) (397 kB) · [MP4](01_pipeline.mp4) (2.4 MB) · [GIF](01_pipeline.gif) (2.7 MB)
* Made by `python3 scripts/make_animations.py flow`, from the trace `pdct_apps.trace`, which is compared with every register of the cycle-accurate model at every clock
* Explained in [`docs/clock_by_clock.md`](../docs/clock_by_clock.md)

## 2. An 8 × 8 block, clock by clock

![An 8 × 8 block, clock by clock](02_block_8x8.svg)

Three blocks of a photograph in the 2-D processor: rows, one memory of 64 words, columns. Each new word takes the place of the word that is read in the same clock. On the right the picture is rebuilt from the coefficients.

* Files: [SVG](02_block_8x8.svg) (338 kB) · [MP4](02_block_8x8.mp4) (1.2 MB) · [GIF](02_block_8x8.gif) (1.2 MB)
* Made by `python3 scripts/make_animations.py block`, from the cycle-accurate model `pdct.pipeline2d`
* Explained in [`docs/clock_by_clock.md`](../docs/clock_by_clock.md#7-an-8--8-block)

## 3. On the Artix-7, clock by clock

![On the Artix-7, clock by clock](03_artix7.svg)

The same three frames of eight pixels on the placed design. A cell is lit while it holds or computes a bit of a frame.

* Files: [SVG](03_artix7.svg) (524 kB) · [MP4](03_artix7.mp4) (1.6 MB) · [GIF](03_artix7.gif) (5.0 MB)
* Made by `python3 scripts/make_animations.py silicon`, from the placement and the netlist simulation in `experiments/results/floorplan.json`
* Explained in [`docs/fpga.md`](../docs/fpga.md)

## 4. A photograph through the Verilog

![A photograph through the Verilog](04_photograph.gif)

A photograph of 384 × 288 pixels goes through the Verilog of the 2-D processor, pixel by pixel, and comes back from its coefficients.

* Files: [MP4](04_photograph.mp4) (414 kB) · [GIF](04_photograph.gif) (593 kB)
* Made by `python3 scripts/make_hero.py`, from a simulation of the RTL with Verilator
* Explained in [`docs/evaluation.md`](../docs/evaluation.md)

## Make them again

```bash
make animations          # the SVG files and this index
make films               # MP4 and GIF as well
python3 scripts/make_animations.py --check
```

The check compares the SVG files with a fresh drawing and `films.json` with the drawings that the films show; CI runs it. All colours are in [`scripts/figs/colors.py`](../scripts/figs/colors.py).
