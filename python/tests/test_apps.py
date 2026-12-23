"""Applications: JPEG files, approximate transforms, sensor signals, on-chip self-test model."""
import io

import numpy as np
import pytest

from pdct import bist, core8, dct2d, images
from pdct.core8 import Config
from pdct_apps import approx, bdrate, jpeg, sensor

PIL = pytest.importorskip("PIL.Image")


def _decode(data: bytes) -> np.ndarray:
    return np.asarray(PIL.open(io.BytesIO(data)))


@pytest.fixture(scope="module")
def picture():
    return np.asarray(images.load("camera"))[100:233, 60:259]          # sides that are not multiples of 8


@pytest.mark.parametrize("dct", (None, (12, "paper"), (16, "fine")))
@pytest.mark.parametrize("quality", (20, 75, 95))
def test_jpeg_file_is_what_the_model_predicts(picture, dct, quality):
    f = jpeg.encode(picture, quality, dct)
    tab = jpeg.quant_table(quality)
    q = jpeg.quantise(jpeg.forward(jpeg.plane_blocks(picture), dct), tab)
    out = _decode(f)
    assert out.shape == picture.shape
    assert np.abs(out.astype(int) - jpeg.decode_plane(q, tab, picture.shape).astype(int)).max() <= 2   # integer IDCT of libjpeg
    scan = f[f.index(b"\xFF\xDA") + 10:-2].replace(b"\xFF\x00", b"\xFF")
    assert len(scan) == -(-jpeg.bits(q) // 8)                          # length predicted without writing the file


def test_jpeg_matches_libjpeg(picture):
    b = io.BytesIO()
    PIL.fromarray(picture).save(b, "JPEG", quality=75)
    ref = len(b.getvalue())
    ours = jpeg.encode(picture, 75)
    assert abs(len(ours) / ref - 1) < 0.02
    assert abs(dct2d.psnr(picture, _decode(ours)) - dct2d.psnr(picture, _decode(b.getvalue()))) < 0.05


@pytest.mark.parametrize("subsample", (True, False))
def test_jpeg_colour(subsample):
    from skimage import data
    rgb = np.asarray(data.coffee())[40:171, 100:277]
    f = _decode(jpeg.encode(rgb, 90, (12, "paper"), subsample=subsample))
    assert f.shape == rgb.shape and dct2d.psnr(rgb, f) > 32


def test_every_huffman_symbol_has_a_code():
    for name, codes in jpeg.CODES.items():
        assert len(codes) == (12 if name.startswith("dc") else 162)
        assert sum(2.0 ** -ln for _, ln in codes.values()) < 1         # prefix code that leaves all ones free


def test_transform_merit_equals_published_values():
    """Table 2 of Potluri et al., Improved 8-point approximate DCT ..., arXiv:1501.02995."""
    m = {k: approx.merit(t) for k, t in approx.matrices().items()}
    for name, eps, mse, cg, eta in (("DCT", 0, 0, 8.826, 93.991), ("BAS-2008", 5.929, 2.378e-2, 8.120, 86.863),
                                    ("RDCT", 1.794, 0.980e-2, 8.184, 87.432), ("MRDCT", 8.659, 5.939e-2, 7.333, 80.897)):
        assert m[name]["epsilon"] == pytest.approx(eps, abs=1e-3)
        assert m[name]["mse"] == pytest.approx(mse, abs=1e-5)
        assert m[name]["cg"] == pytest.approx(cg, abs=2e-3)
        assert m[name]["eta"] == pytest.approx(eta, abs=3e-3)
    assert m["DCT"]["cg"] - m["processor, paper"]["cg"] < 0.006


def test_processor_matrix_is_what_the_processor_computes():
    x = np.random.default_rng(2).integers(-128, 128, (400, 8))
    y = core8.dct8_approx(x, Config(w=24, mode="paper"))
    assert np.abs(y - x @ approx.processor_matrix("paper").T).max() < 1e-3


def test_bd_rate():
    r = np.array([0.2, 0.4, 0.8, 1.6])
    q = np.array([30.0, 33, 36, 39])
    assert bdrate.bd_rate(r, q, r * 1.1, q) == pytest.approx(10, abs=1e-6)
    assert bdrate.bd_quality(r, q, r, q - 0.5) == pytest.approx(-0.5, abs=1e-6)


def test_selftest_stimulus():
    s, seen = bist.SEED, set()
    for _ in range(3000):
        assert s not in seen
        seen.add(s)
        s = bist.prbs_step(s)
    x, clocks = bist.stimulus()
    assert x.shape == (bist.FRAMES, 8) and 8 * bist.FRAMES < clocks < 10 * bist.FRAMES
    assert set(np.unique(x[7::8])) == {-128, 127}
    assert len({bist.signature(w, m) for w in bist.WS for m in ("paper", "fine")}) == 2 * len(bist.WS)


def test_sensor_coding():
    t = np.arange(8 * 400) / 360
    x = np.round(60 * np.sin(2 * np.pi * 1.3 * t) + 40 * np.exp(-0.5 * (((t % 0.8) - 0.4) / 0.012) ** 2)).astype(np.int64)
    for p in (None, (12, "paper")):
        q, bps = sensor.code(sensor.coefficients(x, p), 4)
        assert bps < 4 and sensor.prd(x, sensor.reconstruct(q, 4)) < 6
    peaks = sensor.r_peaks(x, 360)
    assert sensor.match(peaks, peaks + 10, 360) == (len(peaks), 0, 0)
