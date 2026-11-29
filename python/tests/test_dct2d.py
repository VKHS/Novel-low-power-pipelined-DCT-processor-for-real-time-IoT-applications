"""2-D processors: the 8 x 8 cycle model, scaling, padding."""
import numpy as np
import pytest

from pdct import dct2d, pipeline2d, reference

RNG = np.random.default_rng(41)


@pytest.mark.parametrize("w,mode", [(8, "paper"), (12, "paper"), (16, "fine")])
def test_cycle_model_equals_functional_model(w, mode):
    blocks = RNG.integers(-128, 128, (6, 8, 8))
    got = np.array(pipeline2d.run_blocks(blocks.tolist(), w, mode))
    assert np.array_equal(got, dct2d.dct2d_fixed(blocks, w, mode, 8))


def test_latency_of_the_2d_processor():
    assert pipeline2d.LATENCY_2D == 103


@pytest.mark.parametrize("n,w,tol", [(8, 16, 0.6), (16, 16, 0.9)])
def test_fine_mode_reaches_the_orthonormal_2d_dct(n, w, tol):
    b = RNG.integers(-128, 128, (40, n, n))
    err = np.abs(dct2d.dct2d_approx(b, w, "fine", n) - reference.dct2(b))
    assert err.max() < tol


def test_padding_and_reconstruction_of_odd_sizes():
    img = RNG.integers(0, 256, (37, 53))
    for n in (8, 16):
        c = dct2d.image_coefficients(img, None, n=n)
        assert np.allclose(dct2d.reconstruct(c, img.shape), img)


def test_zigzag_starts_like_jpeg():
    assert dct2d.zigzag(8)[:6].tolist() == [[0, 0], [0, 1], [1, 0], [2, 0], [1, 1], [0, 2]]
    assert len({tuple(rc) for rc in dct2d.zigzag(16)}) == 256
