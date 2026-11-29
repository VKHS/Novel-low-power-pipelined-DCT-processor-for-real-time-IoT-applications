"""The modified Loeffler flow graph (Fig. 3) and the 16-point graph, in floating point."""
import numpy as np
import pytest

from pdct import core16, flowgraph, reference
from pdct.core8 import Config

RNG = np.random.default_rng(11)


def test_graph_with_exact_constants_is_the_dct_over_sqrt2():
    x = RNG.standard_normal((500, 8)) * 100
    assert np.allclose(flowgraph.dct8_graph(x), reference.dct(x) / np.sqrt(2), atol=1e-9)


def test_every_node_of_the_graph_is_named_once():
    outs = [o for _, _, os_, _ in flowgraph.GRAPH8 for o in os_]
    assert len(outs) == len(set(outs)) == 8 * 4
    assert sorted(o for o in outs if o.startswith("X")) == [f"X{k}" for k in range(8)]


def test_stage_one_pairs_neighbours_of_the_in_order_stream():
    pairs = [ins for st, kind, _, ins in flowgraph.GRAPH8 if st == 1]
    assert pairs == [("x0", "x7"), ("x1", "x2"), ("x3", "x4"), ("x5", "x6")]


@pytest.mark.parametrize("mode,floor_db", [("paper", 31.0), ("fine", 85.0)])
def test_sixteen_point_graph_reaches_the_dct(mode, floor_db):
    x = RNG.integers(-128, 128, (3000, 16))
    y = core16.dct16_approx(x, Config(w=24, mode=mode))
    ref = reference.dct(x)
    sqnr = 10 * np.log10((ref ** 2).sum() / ((y - ref) ** 2).sum())
    assert sqnr > floor_db
