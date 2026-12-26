"""The trace behind the animations and the clock-by-clock chapter.

``follow`` compares every tag with the register of the cycle-accurate model in every clock and raises when
one differs, so each run below is also a test of all registers.
"""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest

from pdct.core8 import Config, dct8_fixed
from pdct.pipeline8 import LATENCY
from pdct_apps.trace import BUTTERFLY, follow

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
RNG = np.random.default_rng(5)


def ideal(k):
    n = np.arange(8)
    return (np.sqrt(1 / 8) if k == 0 else 0.5) * np.cos((2 * n + 1) * k * np.pi / 16) / np.sqrt(2)


@pytest.mark.parametrize("w,mode", [(8, "paper"), (12, "paper"), (12, "fine"), (16, "fine")])
def test_words_leave_in_order_with_the_values_of_the_model(w, mode):
    frames, cfg = RNG.integers(-128, 128, (5, 8)), Config(w=w, mode=mode)
    tr = follow(frames.tolist(), cfg)
    out = [o for o in tr.outputs if o is not None]
    assert [o.name for o in out] == [f"X{k}" for k in range(8)] * 5
    assert tr.outputs.index(out[0]) == LATENCY
    assert np.array_equal(np.array([o.raw for o in out]).reshape(5, 8), dct8_fixed(frames, cfg))


@pytest.mark.parametrize("mode,tol", [("paper", 0.012), ("fine", 2e-5)])
def test_recipes_become_the_cosines(mode, tol):
    tr = follow(RNG.integers(-128, 128, (1, 8)).tolist(), Config(w=16, mode=mode))
    for k in range(8):
        assert np.abs(tr.word(0, 4, k).recipe - ideal(k)).max() < tol


def test_a_word_is_its_recipe_applied_to_the_samples():
    frames, cfg = RNG.integers(-128, 128, (4, 8)), Config(w=14, mode="paper")
    tr = follow(frames.tolist(), cfg)
    for w in tr.words.values():
        assert abs(w.recipe @ frames[w.frame] * 2 ** cfg.F - w.raw) <= 2, w.name


def test_every_word_has_a_life_without_gaps():
    tr = follow(RNG.integers(-128, 128, (3, 8)).tolist(), Config())
    assert len(tr.words) == 3 * 40
    for w in tr.words.values():
        assert 0 <= w.born <= w.used
        first = w.born + (w.stage == 0)                       # a sample is at the input before it is in a register
        assert all(t in w.where for t in range(first, w.used + 1)), w.name
        for p in w.parents:
            assert (p.frame, p.stage) == (w.frame, w.stage - 1) and p.used < w.born


def test_units_work_in_the_clocks_of_the_schedule():
    tr = follow(RNG.integers(-128, 128, (4, 8)).tolist(), Config())
    offset = {1: 0, 2: 3, 3: 8}
    for t in range(16, 24):                                   # all stages are full
        for s in (1, 2, 3):
            assert (s in tr.units[t]) == ((t - offset[s]) % 8 in BUTTERFLY[s])
        assert (4 in tr.units[t]) == ((t - 11) % 8 in (4, 5, 7))


# ------------------------------------------------------------------------------------ the moving pictures
def test_track_jumps_eases_and_holds():
    from figs.motion import Track
    k = Track([(1.0, 0.0), (2.0, 10.0, "lin"), (3.0, 4.0, "cut"), (4.0, 8.0, "io")])
    assert [k.at(t)[0] for t in (0, 1, 1.5, 2, 2.99, 3, 4, 9)] == [0, 0, 5, 10, 10, 4, 8, 8]
    assert 4 < k.at(3.2)[0] < 5 < 7 < k.at(3.8)[0] < 8        # slow, fast, slow


def test_smil_and_still_describe_the_same_motion():
    """Key frames read back from the SVG attributes give the values that ``still`` draws."""
    import re

    from figs.motion import EASE, Track, _bezier
    keys = [(0.5, (0.0, 1.0)), (1.5, (4.0, 3.0), "o"), (2.0, (4.0, 9.0), "cut"), (3.0, (8.0, 0.0), "i")]
    a = dict(re.findall(r'(\w+)="([^"]*)"', Track(keys).smil(4.0)))
    vals = [tuple(map(float, v.split())) for v in a["values"].split(";")]
    times = [4 * float(t) for t in a["keyTimes"].split(";")]
    splines = [tuple(map(float, s.split())) for s in a["keySplines"].split(";")]
    assert len(vals) == len(times) == len(splines) + 1 and times == sorted(times) and set(splines) <= set(EASE.values())
    for t in np.linspace(0.01, 3.99, 57):
        i = max(j for j, v in enumerate(times[:-1]) if v <= t)
        f = _bezier(splines[i], (t - times[i]) / (times[i + 1] - times[i]))
        want = [p + (q - p) * f for p, q in zip(vals[i], vals[i + 1])]
        assert np.allclose(Track(keys).at(t), want, atol=2e-3), t


def test_cards_stand_at_their_register_in_every_clock():
    """At the start of clock t the card of a word is at the place that belongs to clock t."""
    from figs import flow8
    from make_animations import FRAMES
    tr = follow([FRAMES[0]], Config(w=12))
    for d in flow8.page_data(FRAMES)["words"]:
        w = tr.word(0, d["stage"], d["index"])
        assert (d["born"], d["used"]) == (w.born, w.used)
        if w.stage < 4:
            assert len(d["at"]) == w.used - w.born + 1 and d["at"] == sorted(d["at"])


@pytest.mark.parametrize("name", ["clock_by_clock", "block_journey", "silicon", "word_map", "fpga_floorplan"])
def test_svg_files_are_plain_and_well_formed(name):
    text = (ROOT / "figures" / f"{name}.svg").read_text(encoding="utf-8")
    root = ET.fromstring(text)
    assert root.tag.endswith("svg") and root.get("viewBox")
    assert "<script" not in text and "href=" not in text and "@import" not in text        # nothing to load, nothing to run


@pytest.mark.parametrize("which", ["flow", "silicon", "block"])
def test_animations_are_up_to_date(which):
    import make_animations as m
    if which == "block":
        pytest.importorskip("skimage")
    name, scene = m.SCENES[which]()
    assert (ROOT / "figures" / f"{name}.svg").read_text(encoding="utf-8") == scene.animated(), "run: python3 scripts/make_animations.py"
