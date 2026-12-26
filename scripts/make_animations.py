#!/usr/bin/env python3
"""The moving pictures of the repository: animated SVG files, drawn from the cycle-accurate models.

    python3 scripts/make_animations.py                      # -> figures/clock_by_clock.svg, block_journey.svg, silicon.svg
    python3 scripts/make_animations.py flow                 # one of them: flow, block, silicon
    python3 scripts/make_animations.py --film out flow      # also out/clock_by_clock.mp4 and .gif (rsvg-convert, ffmpeg)
    python3 scripts/make_animations.py --check              # the committed files equal a fresh drawing

flow     one 8-point DCT: every word of three frames (pdct_apps.trace)
block    an 8 x 8 block: rows, 64-word memory, columns (pdct.pipeline2d)
silicon  the same three frames inside the Artix-7 (experiments/results/floorplan.json)

The files run in every browser, also as <img> of a README.  ``--film`` steps the clock of a scene and
encodes the frames, for places that take only video or GIF.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "python"), str(ROOT / "scripts")]

#: 24 pixels of a row through the cat's eye (scikit-image, CC0), minus 128
FRAMES = [[8, -64, -70, -86, -83, -84, -63, -79], [-58, -30, 0, 12, 26, -2, -11, 1], [14, -64, -74, -56, -26, 3, 1, -49]]


def flow():
    from figs import flow8
    return "clock_by_clock", flow8.scene(FRAMES)[0]


def block():
    from figs import block8x8
    return "block_journey", block8x8.scene()


def silicon():
    from figs import silicon as s
    return "silicon", s.scene(FRAMES)


SCENES = {"flow": flow, "block": block, "silicon": silicon}


def film(name: str, sc, out: Path, fps: int = 30, width: int = 1920, gif_width: int = 1000, gif_fps: int = 15) -> None:
    """Frames of a scene -> H.264 file and GIF."""
    out.mkdir(parents=True, exist_ok=True)
    height = round(width * sc.h / sc.w / 2) * 2
    count = int(sc.dur * fps)
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)

        def one(i: int) -> None:
            svg, png = t / f"{i:05d}.svg", t / f"{i:05d}.png"
            svg.write_text(sc.still(i / fps), encoding="utf-8")
            subprocess.run(["rsvg-convert", "-w", str(width), "-h", str(height), "-b", "white", str(svg), "-o", str(png)], check=True)
            svg.unlink()
        with ThreadPoolExecutor(os.cpu_count() or 1) as ex:
            list(ex.map(one, range(count)))
        src = ["-framerate", str(fps), "-i", str(t / "%05d.png")]
        part = out / f"{name}.part.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *src, "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", str(part)], check=True)
        part.rename(out / f"{name}.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *src, "-vf", f"fps={gif_fps},scale={gif_width}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=160:"
                        "stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle", str(out / f"{name}.gif")], check=True)
    if shutil.which("gifsicle"):
        subprocess.run(["gifsicle", "-b", "-O3", "--lossy=30", "--no-warnings", str(out / f"{name}.gif")], check=True)
    for s in ("mp4", "gif"):
        print(f"{out / name}.{s}: {(out / f'{name}.{s}').stat().st_size / 1e6:.1f} MB")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("which", nargs="*", choices=[*SCENES, []], help="flow, block, silicon (all when left out)")
    ap.add_argument("--film", type=Path, metavar="DIR", help="also write an MP4 and a GIF there")
    ap.add_argument("--check", action="store_true", help="compare with the committed files, write nothing")
    a = ap.parse_args()
    stale = 0
    for w in a.which or SCENES:
        name, sc = SCENES[w]()
        p = ROOT / "figures" / f"{name}.svg"
        if a.check:
            same = p.exists() and p.read_text(encoding="utf-8") == sc.animated()
            print(f"figures/{name}.svg: {'up to date' if same else 'differs; run: python3 scripts/make_animations.py'}")
            stale += not same
            continue
        p.write_text(sc.animated(), encoding="utf-8")
        print(f"figures/{name}.svg: {sc.dur:.1f} s, {p.stat().st_size / 1e3:.0f} kB")
        if a.film:
            film(name, sc, a.film)
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
