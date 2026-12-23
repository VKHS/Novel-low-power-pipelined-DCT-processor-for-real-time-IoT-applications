"""The numbers that README.md and the guides quote are those of the stored results."""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
R = {p.stem: json.loads(p.read_text()) for p in (ROOT / "experiments" / "results").glob("*.json")}
README = (ROOT / "README.md").read_text(encoding="utf-8")


def row(name, **kw):
    return next(r for r in R[name]["rows"] if all(r.get(k) == v for k, v in kw.items()))


def test_comparison_table():
    lines = [ln for ln in README.splitlines() if ln.startswith("|")]
    for label, design, pipe, pnr, asic in (("`PIPE = 4`", "compact", 4, "compact", "compact"), ("`PIPE = 0`", "compact", 0, "compact", "compact"),
                                           ("LUT multipliers", "even-odd, LUT multipliers", 0, "even-odd", "even-odd"),
                                           ("DSP slices", "even-odd, DSP slices", 0, "even-odd DSP", None)):
        cells = [c.strip(" *") for c in next(ln for ln in lines if label in ln).strip("|").split("|")]
        s = row("synthesis", design=design, w=8, pipe=pipe)
        p = row("place_route", device="xc7a50t-1", design=pnr, w=8, pipe=pipe)
        want = [str(s["lut"]), str(s["ff"]), str(s["dsp"]), f"{p['mhz_median']:.0f}"]
        want.append(f"{row('asic', design=asic, w=8, pipe=pipe)['power_photo']['pj_per_sample']:.1f}" if asic else "–")
        assert cells[1:] == want, label


def test_headline_numbers():
    core, clock = row("synthesis", design="compact", w=8, pipe=4), row("place_route", device="xc7a50t-1", design="compact", w=8, pipe=4)
    assert f"{core['lut']} LUTs, no DSP block, {clock['mhz_median']:.0f} MHz on an Artix-7" in README
    two, clk = row("synthesis", design="2-D compact", w=12, pipe=4), row("place_route", design="2-D compact", w=12, pipe=4)["mhz_median"]
    flat = " ".join(README.split())
    assert f"At {clk:.0f} MHz ({two['lut'] + two['lut_ram']} LUTs with the memory, W = 12, `PIPE = 4`) that is {clk * 1e6 / (1920 * 1088):.0f} frames" in flat
    unit = {r["design"]: r["lut"] for r in R["synthesis"]["rows"]}
    assert f"the rotation unit shrinks from {unit['unit: rotation, Fig. 5']} to {unit['unit: rotation, folded']}" in flat
    assert f"in {row('synthesis', design='fig5', w=8)['lut']} LUTs" in flat
    big, conv = row("synthesis", design="compact", w=16, mode="fine", pipe=0)["lut"], row("synthesis", design="even-odd, LUT multipliers", w=16)["lut"]
    assert f"core needs {big} against {conv:,} LUTs" in flat
    assert row("asic", design="even-odd", w=16)["gate_equivalents"] < row("asic", design="compact", w=16, pipe=0)["gate_equivalents"]
    assert f"{row('place_route', device='ice40up5k', design='compact', pipe=4)['mhz_median']:.0f} MHz on an iCE40 UP5K" in flat


def test_verification_numbers():
    for n in (R["rtl_exhaustive"]["total_outputs"], R["rtl_stress"]["total"]["words_compared"], R["rtl_photos"]["total_coefficients"]):
        assert f"{n:,}" in README
    f = [100 * r["found_by_selftest"] / r["faults"] for r in R["fault_coverage"]["rows"]]
    assert f"{min(f):.0f} to {max(f):.0f} % of all stuck-at faults" in README


def test_picture_and_signal_numbers():
    jpeg = row("jpeg_rd", transform="processor, paper, W = 12")["bd_rate_percent"]
    flat = " ".join(README.split())
    assert f"bit rate at equal quality by {jpeg:+.2f} %".replace("-", "−") in flat
    assert f"an SSIM of {row('bsd100', n=8, mode='paper', w=12)['ssim_mean']:.3f}" in flat
    ref = {r["step"]: r for r in R["ecg"]["rows"] if r["dct"] == "double precision"}
    for r in R["ecg"]["rows"]:
        if r["dct"] == "paper, W = 12" and r["step"] >= 2:
            q = ref[r["step"]]
            assert abs(r["compression"] / q["compression"] - 1) < 0.01 and abs(r["prdn_percent"] - q["prdn_percent"]) < 0.05
            assert r["beats_found"] == q["beats_found"]


@pytest.mark.parametrize("doc", ["README.md", "examples/README.md", "experiments/README.md", "demo/README.md", "CONTRIBUTING.md", "rtl/README.md",
                                 "examples/icebreaker/README.md", "docs/implementation.md", "docs/evaluation.md"])
def test_local_links_exist(doc):
    import re
    base = (ROOT / doc).parent
    for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", (ROOT / doc).read_text(encoding="utf-8")):
        if "://" not in target:
            assert (base / target).exists(), f"{doc}: {target}"
