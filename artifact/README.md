# Results page

[`index.html`](index.html) is one self-contained page: the results of the repository together
with the evidence behind each number. It needs no network access and no other file; download it
and open it in a browser. The theme follows the system setting and can be switched with the
button in the header; the charts can be shown as tables.

## What the page shows

| Section | Content | Computed by |
|---|---|---|
| Claims | 15 claims, each with its evidence, the command that reproduces it and its basis | `pdct.evidence.claims` |
| Re-run in this browser | the ten golden vector sets are hashed (SHA-256) and replayed through a JavaScript model of the pipeline written for the page (clock by clock, input pauses included); thirteen deliberate faults in constants, rounding rules and the stage schedule show that the vectors can fail | `artifact/src/model.js`, `sha256.js` |
| Accuracy | 1-D SQNR of the 8- and 16-point processors against W for both constant sets; SSIM of the photographs beside Tables 6 and 7 of the paper; mean PSNR | `pdct.analysis.accuracy_1d`, `photos` |
| Photographs and sizes | twelve photographs at their own sizes (heat table, both block sizes, both constant sets); three scenes from QCIF to 1080p; frame timing; zonal compression | `pdct.analysis.photos`, `resolution_ladder`, `compression` |
| Pipeline | timing of four frames through the four stages and the shared rotation unit; every register; adders; switching activity | `pdct.analysis.stage_timing`, `register_inventory`, `adder_inventory`, `toggle_activity` |
| Constants | the rotation unit of both constant sets and of the 16-point processor; Fig. 6 against the gains the flow graph needs, recomputed in the page | `pdct.rotator`, `pdct.core16` |
| FPGA figures | Tables 3 and 4 of the paper as quoted; the row of this repository's RTL stays red until the Vivado figures are entered | `scripts/vivado_synth.tcl` |

## Basis of a number

| Label | Meaning |
|---|---|
| built | computed by `python/pdct/evidence.py` from the bit-accurate and cycle-accurate models and the golden vectors when the page is built |
| CI | established by a CI job that runs outside Python (Verilog simulation, HLS C simulation, MATLAB/Octave) |
| paper | quoted from the paper, not re-measured here |
| pending | not measured yet (shown in red) |

No value on the page is estimated or projected.

## Commands

```bash
python3 scripts/make_artifact.py              # recompute everything (about a minute), write data/evidence.json and index.html
python3 scripts/make_artifact.py --assemble   # keep data/evidence.json, rebuild index.html only
python3 scripts/make_artifact.py --check      # recompute and compare with what is committed (used by CI)
node artifact/tests/selfcheck.js              # the page model, SHA-256 and the build record, without a browser
```

`--check` compares integers, text and flags exactly and floating-point values within 2·10⁻⁴
absolute or 10⁻⁶ relative; the `environment` block is not compared. The CI job installs the
package versions recorded in that block.

## FPGA figures of this repository

`data/fpga_measured.template.json` explains how to fill `data/fpga_measured.json` from the
reports of `scripts/vivado_synth.tcl`. Once the file exists, the page shows the measured row in
place of the red cells and claim C15 changes from pending to measured.

## Files

| File | Role |
|---|---|
| `src/template.html`, `src/style.css`, `src/app.js` | the page |
| `src/model.js` | the page model: constants, rounding rules, the four stages, the 2-D processor, the 16-point processor |
| `src/sha256.js` | SHA-256 (FIPS 180-4) |
| `data/evidence.json` | the build record: every number of the page, the claims, digests of the sources and vectors |
| `tests/selfcheck.js` | the page's checks under Node |
