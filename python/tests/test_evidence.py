"""The data of the results page: freshness and consistency.  The full recomputation of every
number is ``python3 scripts/make_artifact.py --check``; these tests are the fast part of it."""
import importlib.util
import json
from pathlib import Path

from pdct import evidence

ROOT = Path(__file__).resolve().parents[2]
EV = json.loads((ROOT / "artifact" / "data" / "evidence.json").read_text(encoding="utf-8"))


def _make_artifact():
    spec = importlib.util.spec_from_file_location("make_artifact", ROOT / "scripts" / "make_artifact.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_evidence_was_built_from_these_sources():
    assert EV["meta"]["source"] == evidence.source_digest(ROOT), "run: python3 scripts/make_artifact.py"


def test_claims_are_numbered_and_have_a_basis():
    ids = [c["id"] for c in EV["claims"]]
    assert ids == [f"C{i}" for i in range(1, len(ids) + 1)]
    assert {c["basis"] for c in EV["claims"]} <= {"built", "ci", "paper", "pending"}
    assert all(c["claim"] and c["evidence"] and c["reproduce"] for c in EV["claims"])


def test_second_routes_and_fault_controls_passed():
    assert all(c["ok"] for c in EV["cross_checks"])
    assert all(c["detected"] for c in EV["controls"])


def test_vector_digests_match_the_files():
    sets = evidence.vector_sets(ROOT)
    assert sets == EV["vectors"]


def test_page_is_assembled_from_the_committed_inputs():
    page = (ROOT / "artifact" / "index.html").read_text(encoding="utf-8")
    assert page == _make_artifact().assemble(EV), "run: python3 scripts/make_artifact.py --assemble"
