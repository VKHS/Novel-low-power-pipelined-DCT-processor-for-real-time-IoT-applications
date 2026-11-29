"""Bit-accurate 8-point model: accuracy, full scale and the range of every node."""
import itertools

import numpy as np
import pytest

from pdct import core8, reference, rotator
from pdct.core8 import Config

RNG = np.random.default_rng(21)
X = RNG.integers(-128, 128, (20000, 8))
NEAR = np.array([-128, -127, 126, 127])[np.array(list(itertools.product(range(4), repeat=8)))]


def sqnr(cfg):
    ref = reference.dct(X)
    err = core8.dct8_approx(X, cfg) - ref
    return 10 * np.log10((ref ** 2).sum() / (err ** 2).sum())


@pytest.mark.parametrize("mode,w,lo,hi", [
    ("paper", 8, 30.0, 31.5), ("paper", 10, 35.3, 36.3), ("paper", 12, 36.0, 36.6), ("paper", 16, 36.0, 36.6),
    ("fine", 8, 31.5, 32.8), ("fine", 12, 61.5, 63.0), ("fine", 16, 84.0, 86.0)])
def test_sqnr(mode, w, lo, hi):
    assert lo < sqnr(Config(w=w, mode=mode)) < hi


def test_paper_mode_levels_off_at_the_constant_errors():
    s = [sqnr(Config(w=w, mode="paper")) for w in (13, 14, 15, 16, 20)]
    assert max(s) - min(s) < 0.05


@pytest.mark.parametrize("w", range(8, 17))
def test_full_scale_dc(w):
    for mode in rotator.MODE_NAMES:
        y = core8.dct8_fixed(np.full(8, -128), Config(w=w, mode=mode))
        assert list(y) == [-(1 << (w - 1))] + [0] * 7


@pytest.mark.parametrize("w", [8, 9, 10, 12, 14, 16])
@pytest.mark.parametrize("mode", rotator.MODE_NAMES)
def test_no_node_leaves_its_range(w, mode):
    """Every word between the stages fits W bits and every word inside the rotation unit fits
    the width that rtl/pdct_rot.v declares, on the 4^8 near-corner and 20 000 random inputs."""
    cfg = Config(w=w, mode=mode)
    tr = {}
    core8.dct8_fixed(np.concatenate([NEAR, X]), cfg, trace=tr)
    lo, hi = -(1 << (w - 1)), (1 << (w - 1)) - 1
    for stage in ("in", "s1", "s2", "s3", "out"):
        for v in tr[stage]:
            assert lo <= v.min() and v.max() <= hi, stage
    wid = rotator.widths(w, cfg.M)
    for k in (1, 2, 3):
        for name, key in (("rsu", "rsu"), ("rot", "rot")):
            for v in tr[f"COR.{k}"][name]:
                assert -(1 << (wid[key] - 1)) <= v.min() and v.max() < (1 << (wid[key] - 1))


def test_word_lengths_below_nine_round_the_input():
    cfg = Config(w=8)
    assert cfg.F == -1 and cfg.align == -1
    assert list(core8.align_input(np.array([-128, -127, 127, 1, -1]), cfg)) == [-64, -63, 63, 1, -1]
