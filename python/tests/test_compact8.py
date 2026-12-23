"""The compact architecture: exact coefficients of the folded rotation unit, register-level model
against the pipeline of Fig. 5, control store, register count."""
from fractions import Fraction

import numpy as np
import pytest

from pdct import compact8, core8, folded, pipeline8, rotator
from pdct.core8 import Config

RNG = np.random.default_rng(47)


@pytest.mark.parametrize("mode", rotator.MODE_NAMES)
def test_folded_coefficients_are_exact(mode):
    rows = folded.prove(mode)
    assert len(rows) == 8 and all(r["equal"] for r in rows)


def test_a_changed_shift_is_noticed(monkeypatch):
    ch = folded.CHAINS["paper"]
    ops = {k: list(v) for k, v in ch.ops.items()}
    u, s, g = ops[2][3]
    ops[2][3] = (u, s + 1, g)
    bad = folded.Chain(ops={k: tuple(v) for k, v in ops.items()}, point=ch.point, bypass=ch.bypass, cuts=ch.cuts)
    monkeypatch.setitem(folded.CHAINS, "paper", bad)
    assert [r["output"] for r in folded.prove("paper") if not r["equal"]] == [2, 6]


@pytest.mark.parametrize("mode", rotator.MODE_NAMES)
@pytest.mark.parametrize("pipe", (0, 1, 2, 3, 4))
def test_stream_equals_fig5_pipeline(mode, pipe):
    cfg = Config(w=8 if mode == "paper" else 14, mode=mode)
    frames = RNG.integers(-128, 128, (40, 8)).tolist()
    gaps = set(RNG.choice(np.arange(300), 60, replace=False).tolist())
    ref, clocks = pipeline8.run_frames(frames, cfg, gaps=gaps)
    out, clk = compact8.run_frames(frames, cfg, gaps=gaps, pipe=pipe)
    assert out == ref
    if pipe == 0:
        assert clk == clocks                  # the same clocks as Fig. 5, pauses included


def test_extreme_frames():
    cfg = Config(w=8)
    v = np.array([-128, 127])
    frames = v[np.array(np.meshgrid(*[[0, 1]] * 8)).reshape(8, -1).T]
    out, _ = compact8.run_frames(frames.tolist(), cfg)
    assert np.array_equal(np.array(out), core8.dct8_fixed(frames, cfg))


@pytest.mark.parametrize("mode", rotator.MODE_NAMES)
def test_control_store_covers_the_schedule(mode):
    """Every output takes its operands from the registers that hold the right stage-3 words."""
    arrival = {0: 0, 2: 1, 1: 2, 6: 3, 3: 4, 5: 5, 4: 6, 7: 7}        # stage-4 phase of each word
    for c, (o, sa, sb) in compact8.OPERANDS.items():
        k, na, nb, _, _ = folded.SCHEDULE[o]
        assert (c - 4) % 8 == o
        for node, src in ((na, sa), (nb, sb)):
            if node is None:
                assert k == 0
            elif src == "IN":
                assert arrival[node] == c
    t = compact8.control_tables(mode, 0)
    assert all(0 <= v < 256 for v in t.values())
    assert [t["k1"] >> c & 1 for c in range(8)] == [folded.SCHEDULE[(c - 4) % 8][0] >> 1 for c in range(8)]
    assert [c & 1 for c in range(8)] == [folded.SCHEDULE[(c - 4) % 8][0] & 1 for c in range(8)]


def test_scaling_split():
    """z c = (z + r z / 2^S) / 2 for both stage-3 constants."""
    for mode in rotator.MODES.values():
        r, s = compact8.ss2_split(mode)
        assert (1 + Fraction(r, 1 << s)) / 2 == sum(Fraction(g, 1 << sh) for sh, g in mode.ss2)


def test_register_count_is_below_fig5():
    from pdct.analysis import register_inventory
    total = lambda rows: sum(r["total_bits"] for r in rows)                      # noqa: E731
    for w in (8, 12, 16):
        assert total(compact8.register_inventory(w)) < total(register_inventory(w))
    assert total(compact8.register_inventory(8)) == 350
