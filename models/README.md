# Model files

ONNX graphs and HDF5 files of every processor of this repository, written by `scripts/make_models.py` from the bit-accurate Python models (`python/pdct`) and the build record (`artifact/data/evidence.json`). What the files hold, the interface of the graphs, the layout of the HDF5 files, examples and the checks: [docs/models.md](../docs/models.md).

This index is written by the generator; `python scripts/make_models.py --check` fails when the index, a graph or an HDF5 file differs from what the current sources give.

## ONNX graphs (`onnx/`), opset 18, IR version 8, local functions in domain `pdct`

| file | graph | nodes | local functions | bytes | SHA-256 (first 16) |
|---|---|---:|---|---:|---|
| `pdct8_fine.onnx` | 8-point DCT processor, the fine constants (bit-accurate) | 195 | rne24, rno1, rno14 | 14,856 | `6a1c1831e38aa9f1` |
| `pdct8_paper.onnx` | 8-point DCT processor, the paper's constants (bit-accurate) | 185 | rne18, rno1, rno4 | 14,112 | `7242696e31d4c9b2` |
| `pdct16_fine.onnx` | 16-point DCT processor, the fine constants (bit-accurate) | 495 | rne22, rne24, rno1, rno14, rno15 | 30,930 | `5fc9c72d33b03c49` |
| `pdct16_paper.onnx` | 16-point DCT processor, the paper's constants (bit-accurate) | 407 | rne16, rne18, rno1, rno4, rno5 | 26,238 | `0c17c32bf3846f22` |
| `pdct2d8_fine.onnx` | 2-D 8 x 8 DCT processor, the fine constants (bit-accurate) | 359 | rne24, rno1, rno14 | 24,276 | `b4a7403146b48e26` |
| `pdct2d8_paper.onnx` | 2-D 8 x 8 DCT processor, the paper's constants (bit-accurate) | 339 | rne18, rno1, rno4 | 22,904 | `0a927001da994489` |
| `pdct2d16_fine.onnx` | 2-D 16 x 16 DCT processor, the fine constants (bit-accurate) | 943 | rne22, rne24, rno1, rno14, rno15 | 54,206 | `9abcbb9f1fef8f8f` |
| `pdct2d16_paper.onnx` | 2-D 16 x 16 DCT processor, the paper's constants (bit-accurate) | 767 | rne16, rne18, rno1, rno4, rno5 | 44,980 | `0ecddb620ae6b3b5` |
| `dct8_reference.onnx` | DCT-II reference, M = 8 | 1 | - | 1,105 | `02288a7a822dc63e` |
| `dct16_reference.onnx` | DCT-II reference, M = 16 | 1 | - | 2,644 | `f80fac26e66c17a6` |
| `dct2d8_reference.onnx` | 2-D DCT-II reference, M = 8 | 2 | - | 1,687 | `498cbb7090c9875a` |
| `dct2d16_reference.onnx` | 2-D DCT-II reference, M = 16 | 2 | - | 4,762 | `cc9342100f55b14f` |

### What the processor graphs contain

Nodes by what they are in the hardware: adders and subtracters (`Add`, `Sub`, `Neg`), wiring shifts (`Mul` by 2^k, named `shl<k>`), Gaussian-integer products (`Mul` by an integer constant of a rotation unit), the calls of each kind of rounding function, and the interface (input words and their alignment to W, output packing and scaling). The adders, shifts and products are those of the bit-accurate model; in hardware each product by a constant is a shift-add network with the same integer result.

| graph | nodes | adders | wiring shifts | Gaussian-integer products | rno1 | rno<s> | rne<s> | rnd<s> | interface |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `pdct8_fine` | 195 | 61 | 40 | 12 | 16 | 2 | 6 | 0 | 58 |
| `pdct8_paper` | 185 | 57 | 34 | 12 | 16 | 2 | 6 | 0 | 58 |
| `pdct16_fine` | 495 | 185 | 128 | 24 | 36 | 10 | 14 | 0 | 98 |
| `pdct16_paper` | 407 | 145 | 80 | 24 | 36 | 10 | 14 | 0 | 98 |
| `pdct2d8_fine` | 359 | 122 | 80 | 24 | 32 | 4 | 12 | 0 | 85 |
| `pdct2d8_paper` | 339 | 114 | 68 | 24 | 32 | 4 | 12 | 0 | 85 |
| `pdct2d16_fine` | 943 | 370 | 256 | 48 | 72 | 20 | 28 | 0 | 149 |
| `pdct2d16_paper` | 767 | 290 | 160 | 48 | 72 | 20 | 28 | 0 | 149 |

## HDF5 files (`h5/`)

| file | processor | groups | vector sets | content SHA-256 (first 16) |
|---|---|---|---|---|
| `pdct8_fine.h5` | 8-point DCT processor, the fine constants | transform, architecture, timing, operations, fpga, evaluation, accuracy, vectors, onnx | d2_fine_w16, p8_fine_w12, p8_fine_w16 | `99c7a5c0b2e9545d` |
| `pdct8_paper.h5` | 8-point DCT processor, the paper's constants | transform, architecture, timing, operations, fpga, evaluation, accuracy, vectors, onnx | d2_paper_w12, p8_paper_w8, p8_paper_w10, p8_paper_w12, p8_paper_w16 | `ce7be9bec9e10847` |
| `pdct16_fine.h5` | 16-point DCT processor, the fine constants | transform, architecture, timing, operations, fpga, evaluation, accuracy, vectors, onnx | p16_fine_w16 | `7cdb48a8f115edc5` |
| `pdct16_paper.h5` | 16-point DCT processor, the paper's constants | transform, architecture, timing, operations, fpga, evaluation, accuracy, vectors, onnx | p16_paper_w12 | `0dcadae0934038d5` |

The content SHA-256 is the root attribute `content_sha256` of each file: a digest of the names, types, shapes and values of every group, dataset and attribute, independent of chunking, compression and the HDF5 library version (`scripts/modelfiles/hdf5.py`).

## Golden vector sets replayed through the graphs

Before it writes anything the generator runs every set through the graphs in ONNX Runtime and in the repository's NumPy interpreter of the graphs (`scripts/modelfiles/evaluate.py`) and requires every output word to equal the golden file.

| vector set | graph | W | frames | output words |
|---|---|---:|---:|---:|
| `p8_paper_w8` | `pdct8_paper.onnx` | 8 | 96 | 768 |
| `p8_paper_w10` | `pdct8_paper.onnx` | 10 | 96 | 768 |
| `p8_paper_w12` | `pdct8_paper.onnx` | 12 | 96 | 768 |
| `p8_paper_w16` | `pdct8_paper.onnx` | 16 | 96 | 768 |
| `p8_fine_w12` | `pdct8_fine.onnx` | 12 | 96 | 768 |
| `p8_fine_w16` | `pdct8_fine.onnx` | 16 | 96 | 768 |
| `d2_paper_w12` | `pdct2d8_paper.onnx` | 12 | 12 | 768 |
| `d2_fine_w16` | `pdct2d8_fine.onnx` | 16 | 12 | 768 |
| `p16_paper_w12` | `pdct16_paper.onnx` | 12 | 96 | 1,536 |
| `p16_fine_w16` | `pdct16_fine.onnx` | 16 | 96 | 1,536 |
| **total** | | | 792 | 9,216 |

## Layout of `h5/pdct16_paper.h5`

Groups end in `/`; datasets show their type and shape; `@` lists the attributes of the group above. The other files have the same layout with the parts that exist for their size.

```
@ constant_set, contents, doi, generator, license, onnx_files, output_gain, paper, repository
  source_sha256, title, transform_size, word_format
transform/
    @ description, max_abs_error, processor_gain, sqnr_limit_db
    dct                          float64 [16 x 16]
    effective                    float64 [16 x 16]
    error                        float64 [16 x 16]
architecture/
    @ description
    pipeline8/
        @ rows
        stage                        int64 [4]
        starts                       int64 [4]
        output_order                 string [4]
        latency                      int64 [4]
        storage                      string [4]
    registers8/
        paper_w8/
            @ rows
            stage                        int64 [23]
            name                         string [23]
            role                         string [23]
            count                        int64 [23]
            bits                         int64 [23]
            total_bits                   int64 [23]
        paper_w12/
            @ rows
            stage                        int64 [23]
            name                         string [23]
            role                         string [23]
            count                        int64 [23]
            bits                         int64 [23]
            total_bits                   int64 [23]
        paper_w16/
            @ rows
            stage                        int64 [23]
            name                         string [23]
            role                         string [23]
            count                        int64 [23]
            bits                         int64 [23]
            total_bits                   int64 [23]
    adders8/
        @ rows
        stage                        int64 [10]
        unit                         string [10]
        adders                       int64 [10]
        note                         string [10]
    rotation_units8/
        @ E, G, S2, description, ss2_terms, ss2_value
        COR.1/
            @ D_im, D_re, U, a, angle_deg, angle_err_rad, b, gain, gain_err, gain_err_im, gain_needed
              inputs, k, name, outputs, radius, realised_deg, rot_terms, rsd_terms, rsu_terms
            rsu_terms                    int64 [2 x 2]
            rsd_re_terms                 int64 [2 x 2]
            rsd_im_terms                 int64 [2 x 2]
        COR.2/
            @ D_im, D_re, U, a, angle_deg, angle_err_rad, b, gain, gain_err, gain_err_im, gain_needed
              inputs, k, name, outputs, radius, realised_deg, rot_terms, rsd_terms, rsu_terms
            rsu_terms                    int64 [4 x 2]
            rsd_re_terms                 int64 [3 x 2]
            rsd_im_terms                 int64 [3 x 2]
        COR.3/
            @ D_im, D_re, U, a, angle_deg, angle_err_rad, b, gain, gain_err, gain_err_im, gain_needed
              inputs, k, name, outputs, radius, realised_deg, rot_terms, rsd_terms, rsu_terms
            rsu_terms                    int64 [4 x 2]
            rsd_re_terms                 int64 [3 x 2]
            rsd_im_terms                 int64 [3 x 2]
    units16/
        @ description
        unit_A/
            @ E, G, S2
            ss2_terms                    int64 [3 x 2]
            O1/
                @ a, angle, b, gain_needed, realised_angle, realised_gain_im, realised_gain_re
                rsu_terms                    int64 [1 x 2]
                rsd_re_terms                 int64 [3 x 2]
                rsd_im_terms                 int64 [3 x 2]
            O2/
                @ a, angle, b, gain_needed, realised_angle, realised_gain_im, realised_gain_re
                rsu_terms                    int64 [1 x 2]
                rsd_re_terms                 int64 [4 x 2]
                rsd_im_terms                 int64 [4 x 2]
            O3/
                @ a, angle, b, gain_needed, realised_angle, realised_gain_im, realised_gain_re
                rsu_terms                    int64 [1 x 2]
                rsd_re_terms                 int64 [4 x 2]
                rsd_im_terms                 int64 [4 x 2]
            O4/
                @ a, angle, b, gain_needed, realised_angle, realised_gain_im, realised_gain_re
                rsu_terms                    int64 [1 x 2]
                rsd_re_terms                 int64 [3 x 2]
                rsd_im_terms                 int64 [3 x 2]
        unit_B/
            @ E, G, S2
            ss2_terms                    int64 [3 x 2]
            COR.1/
                @ a, angle, b, gain_needed, realised_angle, realised_gain_im, realised_gain_re
                rsu_terms                    int64 [2 x 2]
                rsd_re_terms                 int64 [2 x 2]
                rsd_im_terms                 int64 [2 x 2]
            COR.2/
                @ a, angle, b, gain_needed, realised_angle, realised_gain_im, realised_gain_re
                rsu_terms                    int64 [4 x 2]
                rsd_re_terms                 int64 [3 x 2]
                rsd_im_terms                 int64 [3 x 2]
            COR.3/
                @ a, angle, b, gain_needed, realised_angle, realised_gain_im, realised_gain_re
                rsu_terms                    int64 [4 x 2]
                rsd_re_terms                 int64 [3 x 2]
                rsd_im_terms                 int64 [3 x 2]
timing/
    @ description
operations/
    @ description, rows
    scope                        string [99]
    operation                    string [99]
    count                        int64 [99]
fpga/
    @ DSP, FF, LUT, device, f_mhz, latency_clk, pdp, power_mw, status, throughput_msps, tool
      word_length
evaluation/
    @ status
    bsd100/
        @ description, rows
        n                            int64 [5]
        mode                         string [5]
        w                            int64 [5]
        ssim_mean                    float64 [5]
        psnr_of_mean_mse             float64 [5]
        paper_ssim                   float64 [5]
accuracy/
    sqnr_1d/
        @ description, rows
        n                            int64 [10]
        mode                         string [10]
        w                            int64 [10]
        sqnr                         float64 [10]
        rms                          float64 [10]
        per_output                   string [10]
    photographs/
        @ description, rows
        image                        string [60]
        shape                        string [60]
        n                            int64 [60]
        mode                         string [60]
        w                            int64 [60]
        psnr                         float64 [60]
        exact                        int8 [60]
        ssim                         float64 [60]
        coef_err_rms                 float64 [60]
    compression/
        @ description, rows
        image                        string [16]
        n                            int64 [16]
        keep                         int64 [16]
        ratio                        string [16]
        psnr_hw                      float64 [16]
        ssim_hw                      float64 [16]
        psnr_float                   float64 [16]
        ssim_float                   float64 [16]
    ladder/
        @ rows
        source                       string [45]
        size                         string [45]
        shape                        string [45]
        scale                        float64 [45]
        n                            int64 [45]
        w                            int64 [45]
        mode                         string [45]
        psnr                         float64 [45]
        exact                        int8 [45]
        ssim                         float64 [45]
        coef_err_rms                 float64 [45]
        padded                       string [45]
        blocks                       int64 [45]
        pad_fraction                 float64 [45]
        clocks_per_frame             int64 [45]
        first_coefficient_clock      string [45]
vectors/
    p16_paper_w12/
        @ F, b_in, description, f_in, frames, kind, mode, mode_id, n, sha256_in.txt, sha256_out.txt, w
        x                            int16 [96 x 16]
        X                            int32 [96 x 16]
onnx/
    @ description, file_1d, file_2d, functions, ir_version, nodes_1d, nodes_2d, opset, sha256_1d
      sha256_2d
    model_1d                     uint8 [26238]
    model_2d                     uint8 [44980]
```
