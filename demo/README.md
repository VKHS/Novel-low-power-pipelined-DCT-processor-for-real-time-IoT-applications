# Demos

Eight short programs that show the processor at work. Each one checks its own result and ends with
an error if something is wrong, so together they are an end-to-end test (`python3 demo/run_all.py`,
about ten seconds). Pictures, JPEG files, tables and the video go to `demo/out/`.

| Demo | Shows | Checks |
|---|---|---|
| `01_one_frame.py` | one frame of eight samples on its way through the registers of the compact pipeline, clock by clock | X0 leaves 19 clocks after x0; the words equal the bit-accurate model and lie next to the exact DCT |
| `02_photograph.py` | a photograph through the 8 × 8 processor and back: original, reconstruction and magnified error side by side | PSNR above 40 dB at W = 10 and above 50 dB at W = 12 |
| `03_jpeg_file.py` | standard colour JPEG files whose DCT is the processor | libjpeg reads them; within 0.25 dB and 3 % of the size of the files that libjpeg writes itself |
| `04_rtl_to_jpeg.py` | the Verilog computes every coefficient of a photograph, the program writes the JPEG file | every word equals the model; the file is at most 1 % longer than with a double-precision DCT |
| `05_word_length.py` | what one more bit costs in LUTs and brings in SQNR and SSIM | accuracy never falls with W |
| `06_heartbeat.py` | a heart-rate sensor that sends compressed data | rate at most 1 % above and error within 0.2 points of the double-precision DCT; at least 98 % of the heartbeats found in the decoded signal |
| `07_video.py` | a short Motion-JPEG video, coded frame by frame | every frame decodes with more than 34 dB |
| `08_self_test.py` | the on-chip self-test: a good core passes, cores with a stuck bit fail | signature of the Verilog equals the one of the model |

`04` and `08` need Verilator or Icarus Verilog and are skipped without them; `06` uses the MIT-BIH
record if `python3 experiments/datasets.py` has fetched it, a synthetic ECG otherwise.

```bash
pip install -e "python[figures]"
python3 demo/run_all.py            # all
python3 demo/run_all.py 1 4        # some of them
python3 demo/01_one_frame.py       # one, with its full output
```
