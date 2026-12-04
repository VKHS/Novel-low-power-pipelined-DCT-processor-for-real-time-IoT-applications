"""The model files (models/): ONNX graphs and HDF5 files of every processor.

The ONNX graphs must reproduce every golden vector set and the Python model at every word
length; the HDF5 files must hold what the generator puts in them; both must be up to date."""
import functools
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
EV = json.loads((ROOT / "artifact" / "data" / "evidence.json").read_text(encoding="utf-8"))


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MM = _load("make_models", "scripts/make_models.py")
from modelfiles import evaluate as E, hdf5 as H, onnx_proto as P  # noqa: E402  (path set by make_models)

try:
    import onnxruntime as ort
except ImportError:
    ort = None


@pytest.fixture(scope="module")
def built():
    return MM.build_all()


@functools.lru_cache(maxsize=None)
def _session(name):
    so = ort.SessionOptions()
    so.log_severity_level = 3
    return ort.InferenceSession(str(ROOT / "models" / "onnx" / f"{name}.onnx"), so, providers=["CPUExecutionProvider"])


@functools.lru_cache(maxsize=None)
def _model(name):
    return P.load(ROOT / "models" / "onnx" / f"{name}.onnx")


def _run(name, x, w):
    """(X, X_dct) of a graph: ONNX Runtime when installed, else the repository's interpreter."""
    if ort is not None:
        return _session(name).run(None, {"x": np.asarray(x, dtype=np.int32), "W": np.array(w, dtype=np.int64)})
    return E.run(_model(name), x, w)


@pytest.mark.skipif(ort is None, reason="onnxruntime not installed")
def test_onnx_runtime_reproduces_every_vector_set():
    models = {n.stem: (n.stem, None) for n in (ROOT / "models" / "onnx").glob("pdct*.onnx")}
    res = MM.replay(models, lambda name, x, w: _session(name).run(
        None, {"x": np.asarray(x, dtype=np.int32), "W": np.array(w, dtype=np.int64)}))
    assert len(res) == len(EV["vectors"]["sets"])
    assert all(r["ok"] for r in res), [r["set"] for r in res if not r["ok"]]


def test_numpy_interpreter_reproduces_every_vector_set():
    models = {n.stem: (_model(n.stem), None) for n in (ROOT / "models" / "onnx").glob("pdct*.onnx")}
    res = MM.replay(models, E.run)
    assert all(r["ok"] for r in res), [r["set"] for r in res if not r["ok"]]


@pytest.mark.parametrize("name", ["pdct8_paper", "pdct16_fine"] + (["pdct32_paper", "pdct128_fine"] if MM.EXTENDED else []))
def test_every_word_length_equals_the_python_model(name):
    from pdct.core8 import Config
    M = int(name[4:].split("_")[0])
    mode = name.split("_")[1]
    x = np.random.default_rng(M).integers(-128, 128, (64, M))
    if MM.EXTENDED:
        from pdct import scalable
        ref = lambda w: scalable.dct_fixed(x, M, Config(w=w, mode=mode))  # noqa: E731
        approx = lambda w: scalable.dct_approx(x, M, Config(w=w, mode=mode))  # noqa: E731
    else:
        from pdct import core8, core16
        f = core8 if M == 8 else core16
        ref = lambda w: getattr(f, f"dct{M}_fixed")(x, Config(w=w, mode=mode))  # noqa: E731
        approx = lambda w: getattr(f, f"dct{M}_approx")(x, Config(w=w, mode=mode))  # noqa: E731
    for w in range(8, 25):
        X, Xd = _run(name, x, w)
        assert np.array_equal(X, ref(w)), w
        assert np.allclose(Xd, approx(w), atol=1e-12), w


@pytest.mark.parametrize("M,mode", [(8, "paper"), (16, "fine")] + ([(32, "fine"), (64, "paper")] if MM.EXTENDED else []))
def test_2d_processor_equals_the_python_model(M, mode):
    from pdct import dct2d
    x = np.random.default_rng(M + 1).integers(-128, 128, (6, M, M))
    for w in (8, 12, 16, 24):
        X, Xd = _run(f"pdct2d{M}_{mode}", x, w)
        assert np.array_equal(X, dct2d.dct2d_fixed(x, w, mode, M))
        assert np.allclose(Xd, dct2d.dct2d_approx(x, w, mode, M), atol=1e-12)


def test_reference_graphs_are_the_orthonormal_dct():
    x = np.random.default_rng(5).standard_normal((4, 8))
    m = P.load(ROOT / "models" / "onnx" / "dct8_reference.onnx")
    X = E.evaluate(m, {"x": x})["X"]
    C = MM.dct_matrix(8)
    assert np.allclose(X, x @ C.T)
    assert np.allclose(C @ C.T, np.eye(8))


needs_hdf5 = pytest.mark.skipif(not H.available(), reason="HDF5 C library not installed (libhdf5 or h5py)")


def test_model_files_are_up_to_date(built):
    models, h5 = built
    for name, (m, _) in models.items():
        assert (ROOT / "models" / "onnx" / f"{name}.onnx").read_bytes() == P.dumps(m), name
    replays = MM.replay(models, E.run)
    assert (ROOT / "models" / "README.md").read_text(encoding="utf-8") == MM.index_md(models, h5, replays)
    assert sorted(p.name for p in (ROOT / "models" / "onnx").iterdir()) == sorted(f"{n}.onnx" for n in models)
    assert sorted(p.name for p in (ROOT / "models" / "h5").iterdir()) == sorted(f"{n}.h5" for n in h5)


def test_2d_graph_is_the_2d_dct_in_the_documented_orientation():
    """X[u, v]: u the vertical (row index) frequency, v the horizontal one, as the reference graph C x C^T."""
    x = np.random.default_rng(9).integers(-128, 128, (4, 8, 8))
    _, Xd = _run("pdct2d8_fine", x, 16)
    ref = E.evaluate(_model("dct2d8_reference"), {"x": x.astype(np.float64)})["X"]
    assert np.max(np.abs(Xd - ref)) < 0.5                              # quantisation of W = 16 words
    assert np.max(np.abs(Xd - np.swapaxes(ref, -1, -2))) > 50.0          # the transposed reading is wrong


@needs_hdf5
def test_h5_files_equal_a_rebuild(built):
    _, h5 = built
    for name, spec in h5.items():
        stored, recomputed = H.file_digest(ROOT / "models" / "h5" / f"{name}.h5")
        assert stored == recomputed == H.content_digest(spec), name


@needs_hdf5
def test_h5_files_hold_the_vectors_the_graphs_and_the_transform():
    for path in sorted((ROOT / "models" / "h5").glob("*.h5")):
        t = H.read_tree(path)
        M, mode = int(t["attrs"]["transform_size"]), str(t["attrs"]["constant_set"])
        assert bytes(t["onnx"]["model_1d"]) == (ROOT / "models" / "onnx" / f"pdct{M}_{mode}.onnx").read_bytes()
        assert bytes(t["onnx"]["model_2d"]) == (ROOT / "models" / "onnx" / f"pdct2d{M}_{mode}.onnx").read_bytes()
        C = t["transform"]["dct"]
        assert np.allclose(C @ C.T, np.eye(M))
        assert np.allclose(t["transform"]["effective"] - C, t["transform"]["error"])
        lim = float(t["transform"]["attrs"]["sqnr_limit_db"])
        w24 = next(r["sqnr"] for r in EV["accuracy_1d"]["rows"] if r["n"] == M and r["mode"] == mode and r["w"] == 24)
        assert abs(lim - w24) < 0.25, (M, mode, lim, w24)
        for name, g in t.get("vectors", {}).items():
            if name == "attrs":
                continue
            x = np.loadtxt(ROOT / "vectors" / f"{name}_in.txt", dtype=np.int64, ndmin=2)
            X = np.loadtxt(ROOT / "vectors" / f"{name}_out.txt", dtype=np.int64, ndmin=2)
            assert np.array_equal(np.asarray(g["x"]).reshape(len(x), -1), x)
            assert np.array_equal(g["X"], X)


def test_onnx_checker_accepts_every_graph():
    """The reference checker of the onnx package, with strict shape inference through the local functions."""
    onnx = pytest.importorskip("onnx")
    for path in sorted((ROOT / "models" / "onnx").glob("*.onnx")):
        onnx.checker.check_model(onnx.load(str(path)), full_check=True)


def test_h5py_reads_the_files_if_installed():
    h5py = pytest.importorskip("h5py")
    with h5py.File(ROOT / "models" / "h5" / "pdct8_paper.h5", "r") as f:
        assert f.attrs["transform_size"] == 8
        assert f["transform/dct"].shape == (8, 8)
        assert bytes(f["onnx/model_1d"][()]) == (ROOT / "models" / "onnx" / "pdct8_paper.onnx").read_bytes()
