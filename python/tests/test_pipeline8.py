"""Cycle-accurate model of the 8-point pipeline against the functional model."""
import numpy as np
import pytest

from pdct import core8, pipeline8
from pdct.core8 import Config

RNG = np.random.default_rng(31)


@pytest.mark.parametrize("w,mode", [(8, "paper"), (12, "paper"), (16, "paper"), (12, "fine"), (16, "fine")])
def test_stream_equals_functional_model(w, mode):
    cfg = Config(w=w, mode=mode)
    frames = RNG.integers(-128, 128, (120, 8))
    out, clocks = pipeline8.run_frames(frames.tolist(), cfg)
    assert np.array_equal(np.array(out), core8.dct8_fixed(frames, cfg))
    assert clocks == 8 * len(frames) + pipeline8.LATENCY


def test_paused_input_changes_nothing_but_time():
    cfg = Config(w=12)
    frames = RNG.integers(-128, 128, (60, 8))
    gaps = set(RNG.choice(np.arange(700), 150, replace=False).tolist())
    out, clocks = pipeline8.run_frames(frames.tolist(), cfg, gaps=gaps)
    assert np.array_equal(np.array(out), core8.dct8_fixed(frames, cfg))
    assert clocks == 8 * len(frames) + pipeline8.LATENCY + sum(1 for g in gaps if g < clocks)


def test_latency_and_in_order_output():
    cfg = Config(w=12)
    pipe = pipeline8.Pipeline8(cfg)
    frame = [5, -3, 100, -128, 127, 0, 17, -60]
    first = None
    for t in range(8 + pipeline8.LATENCY + 8):
        y, valid = pipe.step(frame[t] if t < 8 else 0)
        if valid and first is None:
            first = t
            ref = core8.dct8_fixed(np.array(frame), cfg)
            assert y == ref[0]
    assert first == pipeline8.LATENCY == 19


def test_register_plan():
    s = pipeline8.State()
    words = (len(s.L7) + 3) + (len(s.F4) + 1) + (len(s.L2) + 3) + (len(s.DL) + len(s.RE) + len(s.IM) + 3)
    assert words == 40            # W-bit registers; PA and PB of the rotation unit are wider
