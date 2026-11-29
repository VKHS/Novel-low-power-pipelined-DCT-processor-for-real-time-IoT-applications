"""Generated files (RTL rotation unit, stage-3 scaling, HLS and MATLAB constants, vectors) are
up to date with the Python sources."""
import filecmp
from pathlib import Path

from pdct import emit, vectors

ROOT = Path(__file__).resolve().parents[2]


def test_generated_sources_are_up_to_date():
    assert emit.stale() == []


def test_vectors_are_up_to_date(tmp_path):
    vectors.write_all(tmp_path)
    names = sorted(p.name for p in (ROOT / "vectors").iterdir() if p.is_file() and p.name != "README.md")
    assert names == sorted(p.name for p in tmp_path.iterdir())
    _, mismatch, errors = filecmp.cmpfiles(ROOT / "vectors", tmp_path, names, shallow=False)
    assert mismatch == [] and errors == []
