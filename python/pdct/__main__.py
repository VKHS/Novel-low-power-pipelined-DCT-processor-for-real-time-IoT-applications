"""Command line of the models.

    python -m pdct info       constants of both sets, the Fig. 6 note, 1-D accuracy against W
    python -m pdct emit       rewrite the generated RTL, HLS and MATLAB constant files
    python -m pdct vectors    rewrite the golden vectors in vectors/
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import analysis, core16, emit, rotator, vectors

ROOT = Path(__file__).resolve().parents[2]


def info() -> None:
    for m in rotator.MODE_NAMES:
        mode = rotator.MODES[m]
        print(f"constants: {m}   (G = {mode.G}, E = {mode.E} guard bits)")
        for r in rotator.report(m):
            sg = "+" if r["b"] >= 0 else "-"
            print(f"  {r['name']}  {r['a']:4d} {sg} j{abs(r['b']):<4d} angle {r['realised_deg']:+9.4f} deg "
                  f"(target {r['angle_deg']:+8.4f}, error {r['angle_err_rad']:+.2e} rad)   gain {r['gain']:.6f} "
                  f"(needed {r['gain_needed']:.6f}, error {100 * r['gain_err']:+.4f} %)   "
                  f"terms {r['rsu_terms']}+{r['rot_terms']}+{r['rsd_terms']}")
        ss = rotator.ss2_report(m)
        print(f"  stage-3 constant {ss['value']:.10f} ({100 * ss['relative_error']:+.4f} % from sqrt(2)/2, {ss['terms']} terms)")
        for r in core16.rotation_report(m):
            if r["unit"] == "A":
                print(f"  16-point {r['name']}  {r['a']:4d} {'+' if r['b'] >= 0 else '-'} j{abs(r['b']):<4d} "
                      f"angle error {r['angle_err_rad']:+.2e} rad, gain error {100 * r['gain_err']:+.4f} %")
        print()
    print("Fig. 6 radius scale-down blocks read as drawn (best binary point):")
    for f in rotator.paper_rsd_note():
        print(f"  COR.{f['k']}: RSD = {f['D_fig6']} x 2^-{f['best_shift']}, gain {f['gain_at_best_shift']:.4f} "
              f"against {f['needed']:.4f} needed ({100 * f['relative_error']:+.2f} %)")
    print()
    acc = analysis.accuracy_1d()
    print(f"SQNR (dB) on {acc['inputs']} random 8-bit frames")
    ws = list(analysis.WS)
    print(f"  {'W':11s}" + "".join(f"{w:>7d}" for w in ws))
    for n in (8, 16):
        for m in rotator.MODE_NAMES:
            vals = {r["w"]: r["sqnr"] for r in acc["rows"] if r["n"] == n and r["mode"] == m}
            print(f"  {n:2d}-pt {m:5s}" + "".join(f"{vals[w]:7.2f}" for w in ws))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m pdct", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("info", "emit", "vectors"))
    a = ap.parse_args(argv)
    if a.command == "info":
        info()
    elif a.command == "emit":
        for p in emit.write_all(ROOT):
            print("wrote", p)
    else:
        vectors.write_all()
        print("wrote vectors/ (see vectors/manifest.json)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
