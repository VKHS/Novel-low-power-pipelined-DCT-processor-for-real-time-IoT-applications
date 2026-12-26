"""The numbers that README.md and the guides quote are those of the stored results."""
import json
import re
import sys
from pathlib import Path

import pytest

from pdct.analysis import PAPER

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


def test_fpga_table():
    paper = {k: PAPER[k]["Proposed"] for k in ("table3", "table4")}
    rows = [[c.strip() for c in ln.strip("|").split("|")] for ln in README.split("## On the FPGA")[1].split("\n## ")[0].splitlines() if ln.startswith("| ")]
    cells = {r[0]: r[1:] for r in rows}
    for pipe in (0, 4):
        r = row("place_route", device="xc7a50t-1", design="compact", w=8, pipe=pipe)
        assert cells[f"8 points, `PIPE = {pipe}`, placed on an XC7A50T-1"] == [str(r["lut"]), str(r["ff"]), str(r["slices"]), "0", f"{r['mhz_median']:.0f}", str(19 + pipe), "–"]
        red = cells[f"8 points, `PIPE = {pipe}`, XC7A25T with Vivado"]
        assert all("pending" in c for i, c in enumerate(red) if i != 5) and red[5] == str(19 + pipe)
    for label, key in (("8 points, the paper, XC7A25T with Vivado (Table 3, quoted)", "table3"), ("16 points, the paper, XC7A25T with Vivado (Table 4, quoted)", "table4")):
        dsp, lut, ff, lat, _, mhz, mw = paper[key][:7]
        assert cells[label] == [str(lut), str(ff), "–", str(dsp), str(mhz), str(lat), str(mw)]


def test_vivado_files_turn_red_cells_into_numbers(tmp_path, monkeypatch, capsys):
    """A made-up file of the Vivado script reaches its row; the other configuration stays red."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import report_fpga
    (tmp_path / "fpga_measured.json").write_text(json.dumps({"config": "pdct8_core W=8 MODE=0 ARCH=1 PIPE=0, 3.9 ns clock, out of context", "lut": 1460, "ff": 2920,
                                                             "slices": 365, "dsp": 0, "fmax_mhz": 100.4, "power_mw": 7.6}))
    monkeypatch.setattr(report_fpga, "DATA", tmp_path)
    report_fpga.main()
    text = capsys.readouterr().out
    assert "| **compact**, W = 8, `PIPE = 0`, on the XC7A25T with Vivado | 1460 | 2920 | 365 | 10.0 % | 10.0 % | 10.0 % | 100 | 19 |" in text
    assert "| compact, `PIPE = 0` | 8 |" in text
    assert all("pending" in ln for ln in text.splitlines() if ln.startswith("| ") and "`PIPE = 4`, on the XC7A25T" in ln)


def test_fpga_statements():
    flat = " ".join(README.split())
    one, two = row("place_route", device="xc7a50t-1", design="compact", w=8, pipe=4)["slices"], row("place_route", device="xc7a50t-1", design="2-D compact", w=12, pipe=4)["slices"]
    assert f"**{100 * one / 3650:.1f} % of the device.** {one} of the 3,650 slices" in flat and f"with its memory takes {100 * two / 3650:.1f} %" in flat
    best = next(c for c in R["floorplan"]["configurations"] if c["name"] == "compact, PIPE = 4")
    ends = [e["stage"] for e in R["floorplan"]["limits_by_pipe"]["4"]]
    assert ends.count("stage 3") == 3 and ends.count("rotation") == 2 and "in three of five placements it lies in stage 3" in flat
    assert f"the longest path takes {1000 / best['mhz']:.2f} ns" in flat


DOCS = ["README.md", "examples/README.md", "experiments/README.md", "demo/README.md", "CONTRIBUTING.md", "rtl/README.md", "examples/icebreaker/README.md",
        "examples/arty_a7/README.md", "docs/README.md", "docs/implementation.md", "docs/evaluation.md", "docs/fpga.md", "docs/clock_by_clock.md",
        "animations/README.md", "figures/README.md"]


@pytest.mark.parametrize("doc", DOCS)
def test_local_links_exist(doc):
    base = (ROOT / doc).parent
    text = (ROOT / doc).read_text(encoding="utf-8")
    for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", text) + re.findall(r'(?:src|href)="([^"#]+)"', text):
        if "://" not in target:
            assert (base / target).exists(), f"{doc}: {target}"


def anchors(path: Path) -> set:
    """The anchors that GitHub gives to the headings of a Markdown file."""
    text = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.S)
    heads = [re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", h).replace("`", "").replace("*", "") for h in re.findall(r"^#+ (.+)$", text, flags=re.M)]
    return {re.sub(r"[^\w\- ]", "", h.strip().lower()).replace(" ", "-") for h in heads}


@pytest.mark.parametrize("doc", DOCS)
def test_links_to_headings_exist(doc):
    base = (ROOT / doc).parent
    for target, anchor in re.findall(r"\]\(([^)#\s]*)#([^)]+)\)", (ROOT / doc).read_text(encoding="utf-8")):
        file = ROOT / doc if not target else base / target
        if "://" not in target and file.suffix == ".md":
            assert anchor in anchors(file), f"{doc}: {target}#{anchor}"
