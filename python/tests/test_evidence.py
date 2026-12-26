"""The data of the results page: freshness and consistency.  The full recomputation of every
number is ``python3 scripts/make_artifact.py --check``; these tests are the fast part of it."""
import importlib.util
import json
import re
import subprocess
import sys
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
    assert {c["basis"] for c in EV["claims"]} <= {"built", "ci", "tool", "paper", "pending"}
    assert all(c["claim"] and c["evidence"] and c["reproduce"] for c in EV["claims"])


def test_second_routes_and_fault_controls_passed():
    assert all(c["ok"] for c in EV["cross_checks"])
    assert all(c["detected"] for c in EV["controls"])


def test_stored_experiments_belong_to_this_rtl():
    digest = evidence.rtl_digest(ROOT)
    for p in sorted((ROOT / "experiments" / "results").glob("*.json")):
        d = json.loads(p.read_text())
        if "rtl_sha256" in d:
            assert d["rtl_sha256"] == digest, f"rtl/*.v has changed since the last run; run: {d['command']}"


def test_stored_experiments_hold_no_path_of_a_machine():
    for p in sorted((ROOT / "experiments" / "results").glob("*.json")):
        assert not re.search(r"/(home|root|Users|tmp)/", p.read_text()), p.name


def test_stored_experiments_found_no_error():
    R = {p.stem: json.loads(p.read_text()) for p in (ROOT / "experiments" / "results").glob("*.json")}
    assert sum(r["mismatches"] for r in R["rtl_exhaustive"]["rows"]) == 0
    assert R["rtl_stress"]["total"]["word_mismatches"] == R["rtl_stress"]["total"]["valid_mismatches"] == 0
    assert R["rtl_photos"]["total_wrong"] == 0
    assert all(r["netlist_simulation"] is not False for r in R["synthesis"]["rows"])


def test_page_shows_the_stored_experiments():
    assert EV["experiments"] == evidence._clean(evidence.experiments(ROOT)), "run: python3 scripts/make_artifact.py"


def test_reports_equal_a_fresh_run():
    for script, doc in (("report.py", "results.md"), ("report_evaluation.py", "evaluation.md"), ("report_fpga.py", "fpga.md"),
                        ("report_clock.py", "clock_by_clock.md"), ("report_clock.py --csv", "clock_by_clock.csv")):
        name, *options = script.split()
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / name), *options], capture_output=True, text=True, encoding="utf-8", check=True)
        assert r.stdout == (ROOT / "docs" / doc).read_text(encoding="utf-8"), f"run: python3 scripts/{script} > docs/{doc}"


def test_vector_digests_match_the_files():
    sets = evidence.vector_sets(ROOT)
    assert sets == EV["vectors"]


def test_page_is_assembled_from_the_committed_inputs():
    page = (ROOT / "artifact" / "index.html").read_text(encoding="utf-8")
    assert page == _make_artifact().assemble(EV), "run: python3 scripts/make_artifact.py --assemble"
