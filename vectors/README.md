# Golden vectors

Written by `python -m pdct vectors` (`python/pdct/vectors.py`) from the bit-accurate models; the
RTL test benches, the HLS C simulation, the MATLAB tests and the results page read these files.
`pytest python/tests/test_generated.py` regenerates them into a temporary directory and compares.

| Set | Transform | Constants | W | Frames | Input |
|---|---|---|---|---|---|
| `p8_paper_w8`, `_w10`, `_w12`, `_w16` | 8-point, streamed | paper's | 8, 10, 12, 16 | 96 | corners, impulses, photograph rows, random |
| `p8_fine_w12`, `_w16` | 8-point, streamed | fine | 12, 16 | 96 | as above |
| `d2_paper_w12`, `d2_fine_w16` | 8 × 8 2-D, streamed | paper's / fine | 12 / 16 | 12 blocks | corners and photograph blocks |
| `p16_paper_w12`, `p16_fine_w16` | 16-point, per frame | paper's / fine | 12 / 16 | 96 | as the 8-point sets |

Files of a set `<s>`:

| File | Content |
|---|---|
| `<s>_in.txt` | one frame (8, 16 or 64 samples) per line, decimal |
| `<s>_out.txt` | the outputs of each frame, decimal: X0 … X7, X0 … X15, or the 64 coefficients X(u, v) with v outer, u inner |
| `<s>_stim.hex` | streamed sets: one word per clock, `{valid, data[7:0]}` in three hex digits; about 8 % of the clocks are pauses (valid = 0), plus three long pauses, and the last frame is followed by enough enabled clocks to flush the pipeline |
| `<s>_expect.hex` | streamed sets: every valid output word, W-bit two's complement in hex |

`manifest.json` gives, per set, the kind, constant set, W, the number of fraction bits F of the
outputs, the latency, the number of frames, clocks and outputs, and the clock of the first valid
output (the test benches check it).
