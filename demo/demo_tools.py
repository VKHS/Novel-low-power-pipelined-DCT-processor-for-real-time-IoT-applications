"""Helpers of the demos: import paths, output folder, checks."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "python"), str(ROOT / "scripts"), str(ROOT / "experiments")]


class Demo:
    """Collects the checks of one demo; ``finish`` prints them and sets the exit status."""

    def __init__(self, doc: str):
        ap = argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)
        ap.add_argument("--out", default=str(ROOT / "demo" / "out"), help="folder for the files the demo writes")
        self.args = ap.parse_args()
        self.out = Path(self.args.out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.checks: list[tuple[str, bool]] = []
        print(doc.strip().splitlines()[0])
        print()

    def check(self, text: str, ok) -> None:
        self.checks.append((text, bool(ok)))

    def wrote(self, path: Path) -> None:
        p = path.resolve()
        print(f"wrote {p.relative_to(ROOT) if p.is_relative_to(ROOT) else p} ({p.stat().st_size:,} bytes)")

    def finish(self) -> None:
        print()
        for text, ok in self.checks:
            print(f"  [{'ok' if ok else 'FAILED'}] {text}")
        sys.exit(0 if all(ok for _, ok in self.checks) else 1)


def skip(reason: str) -> None:
    print(f"skipped: {reason}")
    sys.exit(77)
