"""Constants of the unified rotation unit against the paper and against the flow graph."""
import math

import numpy as np
import pytest

from pdct import core16, rotator
from pdct.rotator import MODES, value

PAPER = MODES["paper"].rotations


def test_table1_gaussian_integers():
    assert [(PAPER[k].a, PAPER[k].b) for k in (1, 2, 3)] == [(10, -2), (50, 21), (50, 33)]
    assert [round(math.degrees(PAPER[k].angle), 4) for k in (1, 2, 3)] == [-11.25, 22.5, 33.75]


def test_table1_angle_errors():
    errs = [abs(PAPER[k].angle_error) for k in (1, 2, 3)]
    assert errs == sorted(errs)
    assert [round(e, 3) for e in errs] == [0.001, 0.005, 0.006]


def test_rsu_shift_sets_of_fig6():
    for k, f in rotator.PAPER_FIG6.items():
        assert sorted(sh for sh, s in PAPER[k].rsu) == sorted(f["rsu"])
        assert all(s == 1 for _, s in PAPER[k].rsu)


def test_rsd1_of_fig6_with_its_neg():
    r = PAPER[1]
    assert value(r.rsd_re) == 2 ** -3 + 2 ** -5 == 10 / 64
    assert value(r.rsd_im) == -value(r.rsd_re)


def test_fig6_rsd2_rsd3_cannot_give_the_gains_the_graph_needs():
    note = {n["k"]: n for n in rotator.paper_rsd_note()}
    assert abs(note[1]["relative_error"]) < 0.005
    assert note[2]["relative_error"] > 0.15 and note[3]["relative_error"] < -0.15


def test_stage3_constant_is_0_1011_binary():
    assert value(MODES["paper"].ss2) == 0.6875
    assert abs(value(MODES["fine"].ss2) * math.sqrt(2) - 1) < 3e-5


@pytest.mark.parametrize("mode,angle_tol,gain_tol", [("paper", 6e-3, 4.2e-3), ("fine", 4e-5, 2e-5)])
def test_gains_and_angles(mode, angle_tol, gain_tol):
    for r in MODES[mode].rotations.values():
        assert abs(r.angle_error) < angle_tol
        for part in ("re", "im"):
            assert abs(r.gain_error(part)) < gain_tol


def test_sixteen_point_units_use_the_angles_of_table2():
    a = core16.MODES16["paper"]["A"].rotations
    gaussians = {(r.a, r.b) for r in a.values()}
    assert gaussians == {(10, 1), (50, 27), (3, -10), (10, -1)}      # 10 + j, 50 + j27, 10 + j3 (swapped)
    units = {round(abs(math.degrees(r.angle)) / (180 / 32)) for u in ("A", "B")
             for r in core16.MODES16["paper"][u].rotations.values()}
    assert units == {1, 2, 4, 5, 6, 13}                   # 13 pi/32 = pi/2 - 3 pi/32


def test_integer_rotation_matches_its_float_value():
    rng = np.random.default_rng(5)
    p, q = rng.integers(-2000, 2000, 500), rng.integers(-2000, 2000, 500)
    for mode in MODES.values():
        for r in mode.rotations.values():
            xr, xi = rotator.rotate(p, q, r, mode)
            z = (p + 1j * q) * complex(r.a, r.b) * value(r.rsu)
            assert np.all(np.abs(xr - z.real * value(r.rsd_re)) <= 0.5)
            assert np.all(np.abs(xi - z.imag * value(r.rsd_im)) <= 0.5)
