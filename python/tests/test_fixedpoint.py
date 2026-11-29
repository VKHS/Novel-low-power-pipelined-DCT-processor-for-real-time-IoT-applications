"""Rounding primitives that every implementation (Python, RTL, HLS, MATLAB) shares."""
import numpy as np

from pdct.fixedpoint import rne, rno


def test_von_neumann_is_round_half_to_odd_for_one_bit():
    z = np.arange(-64, 64)
    assert np.array_equal(rno(z, 1), (z >> 1) | (z & 1))


def test_rounding_against_exact_fractions():
    z = np.arange(-512, 512)
    for s in (1, 2, 4, 9):
        x = z / 2 ** s
        q_even, q_odd = rne(z, s), rno(z, s)
        assert np.all(np.abs(q_even - x) <= 0.5) and np.all(np.abs(q_odd - x) <= 0.5)
        tie = (z % (1 << s)) == (1 << (s - 1))
        assert np.all(q_even[tie] % 2 == 0) and np.all(q_odd[tie] % 2 == 1)


def test_scalar_and_array_paths_agree():
    z = np.arange(-300, 300)
    for s in (1, 3, 5):
        assert [rne(int(v), s) for v in z] == list(rne(z, s))
        assert [rno(int(v), s) for v in z] == list(rno(z, s))


def test_rounding_is_symmetric_where_the_rotation_unit_relies_on_it():
    z = np.arange(-1000, 1000)
    assert np.array_equal(rne(-z, 7), -rne(z, 7))      # NEG after RSD-1 == rounding of -D R
