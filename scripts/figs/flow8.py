"""The 8-point processor at work: every word of three frames, clock by clock.

The picture is the flow graph of Fig. 3 on the hardware of Fig. 5: one adder pair per stage and one
rotation unit, which the eight lanes share.  Positions follow ``pdct_apps.trace``, so a card is at
clock t where the register file of the cycle-accurate model holds its word; the bars of a card are the
weights with which the eight samples enter the word, the number is its value.
"""
from __future__ import annotations

import math

import numpy as np

from pdct.core8 import Config
from pdct_apps.trace import BUTTERFLY, Trace, follow

from .motion import Scene, actor, n

SANS = "Inter,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif"
MONO = "'JetBrains Mono','SF Mono',SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
BG0, BG1, PANEL, LINE, DOT, INK, INK2 = "#0b1224", "#101a33", "#13203d", "#243558", "#3a507e", "#f2f6ff", "#9db0d3"
FRAME = ("#3fb6ff", "#ff9a3d", "#3ddc97")
FRAME_DIM = ("#1d4f7a", "#7a4a1d", "#1d6b4a")

W, H = 1400, 790
ROW0, PITCH = 174, 62
CARD_W, CARD_H = 62, 52
ENTRY = {0: 118, 1: 398, 2: 682, 3: 950}              # first place of a word in front of stage s + 1
GATE = {0: 242, 1: 520, 2: 790, 3: 1062}              # last place, where the unit takes it
UNIT = {1: 320, 2: 601, 3: 870}
MID = ROW0 + 3.5 * PITCH
ROT = (1126, 1160, 1194)                              # the three register levels of the rotation unit
DOCK = 1282
TILE = 46
TURN = {1: ("−π/16", -11.25), 2: ("π/8", 22.5), 3: ("3π/16", 33.75)}


def y_of(r: float) -> float:
    return ROW0 + PITCH * r


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;")


def text(x, y, s, size, fill=INK, weight=400, anchor="start", font=SANS, extra="") -> str:
    return (f'<text x="{n(x)}" y="{n(y)}" font-family="{font}" font-size="{n(size)}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}"{extra}>{esc(s)}</text>')


def bars(recipe: np.ndarray, w: float, h: float, color: str, x0: float = 0.0, y0: float = 0.0, gap: float = 0.24) -> str:
    """Eight bars around a zero line: the weights of x0 ... x7, scaled to the largest."""
    m = np.abs(recipe).max()
    p = w / 8
    up = down = ""
    for i, v in enumerate(recipe):
        b = abs(v) / m * h / 2
        if b < 0.04 * h:
            continue
        x = x0 - w / 2 + p * (i + gap / 2)
        d = f"M{n(x)} {n(y0)}h{n(p * (1 - gap))}v{n(-b if v > 0 else b)}h{n(-p * (1 - gap))}z"
        if v > 0:
            up += d
        else:
            down += d
    s = f'<path d="M{n(x0 - w / 2)} {n(y0)}h{n(w)}" stroke="{color}" stroke-opacity=".45" stroke-width="1"/>'
    if up:
        s += f'<path d="{up}" fill="{color}"/>'
    if down:
        s += f'<path d="{down}" fill="{color}" fill-opacity=".62"/>'
    return s


def card(recipe, value: float, color: str, w=CARD_W, h=CARD_H, number=True) -> str:
    s = f'<rect x="{n(-w / 2)}" y="{n(-h / 2)}" width="{w}" height="{h}" rx="9" fill="#0e1930" stroke="{color}" stroke-width="1.6"/>'
    s += bars(recipe, w - 12, h - 24 if number else h - 12, color, 0, -8 if number else 0)
    if number:
        s += text(0, h / 2 - 6, fmt(value), 14, INK, 600, "middle", MONO)
    return s


def fmt(v: float) -> str:
    return f"{int(np.floor(abs(v) + 0.5)) * (1 if v >= 0 else -1)}".replace("-", "−")


def dot(color: str, r: float = 7) -> str:
    return f'<circle r="{n(r * 2.6)}" fill="{color}" fill-opacity=".16"/><circle r="{n(r)}" fill="{color}"/>'


def first_x(tr: Trace, stage: int, i: int) -> float:
    """Where a word of this lane appears first: at the gate when it does not have to wait."""
    return places(tr, tr.word(0, stage, i))[0][1]


def places(tr: Trace, w) -> list[tuple[int, float]]:
    """(clock, x) of a word that waits in front of the next stage: one step per clock."""
    a, b = ENTRY[w.stage], GATE[w.stage]
    k = w.used - w.born
    return [(w.born, b)] if k == 0 else [(w.born + i, a + (b - a) * i / k) for i in range(k + 1)]


def pace(clocks: int, slow: float = 1.0):
    """Seconds at the start of every clock: slow at first, then faster."""
    t, s = [0.6], [0.95, 0.80, 0.62, 0.42]
    for c in range(clocks):
        k = 0 if c < 8 else 1 if c < 19 else 2 if c < 27 else 3
        t.append(t[-1] + s[k] * slow)
    return t


def scene(frames, cfg: Config = Config(w=12), slow: float = 1.0, hold: float = 3.0) -> tuple[Scene, Trace]:
    tr = follow(frames, cfg)
    nf = len(frames)
    last = 19 + 8 * nf                                  # clock after the last coefficient
    T = pace(last, slow)
    dur = T[last] + hold

    def at(c: float) -> float:
        """Clock (with fraction) -> seconds."""
        i = max(0, min(int(math.floor(c)), last - 1))
        return T[i] + (c - i) * (T[i + 1] - T[i]) if c >= 0 else T[0] + c * (T[1] - T[0])
    sc = Scene(W, H, dur, "An 8-point DCT clock by clock",
               "Samples enter one per clock, meet their partners in one adder pair per stage, pass one shared rotation unit and leave as "
               "coefficients. The bars of a card show how the eight samples enter the word.", poster=at(17.0))
    sc.defs(f'<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{BG1}"/><stop offset="1" stop-color="{BG0}"/></linearGradient>')
    for i, c in enumerate(FRAME):
        sc.defs(f'<radialGradient id="g{i}"><stop offset="0" stop-color="{c}" stop-opacity=".75"/><stop offset="1" stop-color="{c}" stop-opacity="0"/></radialGradient>')
    sc.static(f'<rect width="{W}" height="{H}" rx="18" fill="url(#bg)"/>')
    _stage_plan(sc, tr)
    _units(sc, tr, at, dur, last)
    _words(sc, tr, at, nf)
    _tiles(sc, tr, frames, at, nf, dur)
    _header(sc, at, last, dur, nf)
    _timeline(sc, at, last, dur, nf)
    return sc, tr


def word_map(frame, out, cfg: Config = Config(w=12)) -> None:
    """All words of one frame in one picture, with the clocks in which each one waits."""
    from pathlib import Path
    tr = follow([frame], cfg)
    sc = Scene(W, H, 1.0, "All words of an 8-point DCT", "Every word of one frame with its value, the samples it holds and the clocks in which it waits.")
    sc.defs(f'<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{BG1}"/><stop offset="1" stop-color="{BG0}"/></linearGradient>')
    sc.static(f'<rect width="{W}" height="{H}" rx="18" fill="url(#bg)"/>')
    _stage_plan(sc, tr)
    s = ""
    col = FRAME[0]
    for stage, x in UNIT.items():
        s += _ring(stage) + _plus_minus(x)
        first, second = (1, 2) if stage < 3 else (2, 1)      # stage 3 subtracts the earlier word from the later one
        when = sorted((u[stage][1].used, u[stage][first].name, u[stage][second].name) for u in tr.units if stage in u)
        for q, (t, a, b) in enumerate(when):
            s += text(x, MID - 148 + 22 * q, f"{t}: {a} ± {b}", 14.5, "#c9d6f2", 500, "middle")
    x0, x1 = ROT[0] - 26, ROT[2] + 26
    s += _rotor()
    ang = {1: "−π/16", 2: "π/8", 3: "3π/16"}
    rot = sorted((u[4][2].used, u[4][1], u[4][2], u[4][3]) for u in tr.units if 4 in u)
    for q, (t, k, a, b) in enumerate(rot):
        s += text((x0 + x1) / 2, MID + 8 + 21 * q, f"{t}: {ang[k]}", 15, "#ffcb85", 600, "middle")
        s += text((x0 + x1) / 2, MID + 110 + 22 * q, f"{a.name}, {b.name} → X{tr.cfg.M.rotations[k].outputs[0]}, X{tr.cfg.M.rotations[k].outputs[1]}", 14.5, "#c9d6f2", 500, "middle")
    for stage in range(4):
        for i in range(8):
            w = tr.word(0, stage, i)
            pl = places(tr, w)
            x = (pl[0][1] + pl[-1][1]) / 2 - (18 if len(pl) > 1 else 24)
            s += f'<g transform="translate({n(x)} {n(y_of(i))})">{card(w.recipe, tr.real(w), col)}</g>'
            span = f"{w.born}" if w.used == w.born else f"{w.born}–{w.used}"
            s += text(x + CARD_W / 2 + 5, y_of(i) - 8, span, 15, INK, 600, "start", MONO)
    for i in range(8):
        w = tr.word(0, 4, i)
        s += f'<g transform="translate({DOCK} {n(y_of(i))})">{card(w.recipe, tr.real(w), col, number=False)}</g>'
        s += text(DOCK + CARD_W / 2 + 10, y_of(i) + 15, fmt(tr.real(w)), 19, col, 700, "start", MONO)
        s += text(DOCK + CARD_W / 2 + 36, y_of(i) - 6, f"at {w.used}", 14, INK2)
    s += text(40, 50, "One frame, all forty words", 31, INK, 700)
    s += text(40, 82, "Beside each card: the clocks in which the word waits. Above and below each unit: the clocks in which it works.", 20, "#c9d6f2")
    s += _legend(792, H - 74)
    s += text(40, H - 80, "Input: " + ", ".join(f"{v}".replace("-", "−") for v in frame) + " (eight pixels, minus 128)", 17, "#c9d6f2")
    s += text(40, H - 54, "W = 12, values in units of one grey level", 17, INK2)
    sc.static(s)
    Path(out).write_text(sc.still(0), encoding="utf-8")


def page_data(frames, cfg: Config = Config(w=12)) -> dict:
    """Schedule and places of the forty words of a frame, for the player on the results page.

    The page computes the values itself (artifact/src/model.js); ``golden`` holds what the Python trace says
    for three frames, so that ``artifact/tests/selfcheck.js`` can compare the two."""
    tr = follow([frames[0]], cfg)
    plan = Scene(W, H, 1.0, "", "")
    _stage_plan(plan, tr)
    r2 = lambda v: None if v is None else [r2(u) for u in v] if isinstance(v, (tuple, list)) else round(float(v), 2)               # noqa: E731
    words = []
    for stage in range(5):
        for i in range(8):
            w = tr.word(0, stage, i)
            d = {"stage": stage, "index": i, "born": w.born, "used": w.used, "parents": [[q.stage, q.index] for q in w.parents],
                 "where": {str(t): r for t, r in w.where.items()}}
            if stage < 4:
                (a, fa, va), (b, fb, vb) = _origin(tr, w), _target(tr, w)
                d |= {"at": [round(x, 1) for _, x in places(tr, w)], "in": [*r2(a), r2(fa), r2(va)], "out": [*r2(b), r2(fb), r2(vb)]}
            else:
                (x, y, start, via), ready = _to_dock(w)
                d |= {"in": [x, y, r2(start), via], "ready": ready}
            words.append(d)
    adds = [[s, u[s][1].used, *(q.index for q in u[s][1:])] for u in tr.units for s in (1, 2, 3) if s in u]
    turns = [[u[4][2].used, u[4][1], *TURN[u[4][1]], u[4][2].index, u[4][3].index] for u in tr.units if 4 in u]
    full = follow(frames, cfg)
    units = "".join(_ring(k) + _plus_minus(x) for k, x in UNIT.items()) + _rotor() + _rotor_text()
    return {"view": [0, ROW0 - 78, W, 7 * PITCH + 130], "plan": "".join(plan.items) + units, "row0": ROW0, "pitch": PITCH, "mid": MID, "unit": UNIT, "rot": ROT,
            "dock": DOCK, "tile": TILE, "card": [CARD_W, CARD_H], "color": FRAME, "dim": FRAME_DIM, "ink": INK, "ink2": INK2, "offset": {1: 0, 2: 3, 3: 8},
            "words": words, "adds": adds, "turns": turns, "latency": 19,
            "golden": {"w": cfg.w, "mode": cfg.mode, "frames": [list(map(int, f)) for f in frames],
                       "raw": [[full.word(f, d["stage"], d["index"]).raw for d in words] for f in range(len(frames))]}}


# ---------------------------------------------------------------------------------------------- parts
def _stage_plan(sc: Scene, tr: Trace) -> None:
    """Lanes, their register places and the ways to the units."""
    s = ""
    names = {1: "Stage 1", 2: "Stage 2", 3: "Stage 3", 4: "Stage 4"}
    subs = {1: "pairs", 2: "pairs of pairs", 3: "all together", 4: "rotate into cosines"}
    box = {1: (82, 364), 2: (366, 646), 3: (648, 912), 4: (914, 1390)}
    for k, (a, b) in box.items():
        s += f'<rect x="{a}" y="{ROW0 - 42}" width="{b - a}" height="{n(7 * PITCH + 84)}" rx="14" fill="{PANEL}" fill-opacity="{.55 if k % 2 else .28}"/>'
        s += text(a + 16, ROW0 - 52, names[k], 17, INK, 650) + text(a + 16 + 70, ROW0 - 52, subs[k], 17, INK2)
    d = dots = spokes = ""
    for stage in range(4):
        for i in range(8):
            w = tr.word(0, stage, i)
            y = y_of(i)
            pl = places(tr, w)
            if len(pl) > 1:
                d += f"M{n(pl[0][1])} {n(y)}H{n(pl[-1][1])}"
            for _, x in pl:
                dots += f'<circle cx="{n(x)}" cy="{n(y)}" r="2.6"/>'
    s += f'<path d="{d}" stroke="{LINE}" stroke-width="2" fill="none"/><g fill="{DOT}">{dots}</g>'
    for stage, ux in UNIT.items():                       # spokes between lanes and the adder of the stage
        ops = {r for v in BUTTERFLY[stage].values() for r in v[:2]}
        for i in range(8):
            y = y_of(i)
            if i in ops:
                spokes += _spoke(GATE[stage - 1], y, ux, MID) + _spoke(ux, MID, first_x(tr, stage, i), y)
            else:
                spokes += _bypass(GATE[stage - 1], y, first_x(tr, stage, i), y)
    for i in range(2, 8):
        spokes += _spoke(GATE[3], y_of(i), ROT[0] - 18, MID)
    for k in (1, 2, 3, 5, 6, 7):
        spokes += _spoke(ROT[2] + 18, MID, DOCK - CARD_W / 2, y_of(k))
    spokes += _bypass(GATE[3], y_of(0), DOCK - CARD_W / 2, y_of(0)) + _over(GATE[3], y_of(1), DOCK - CARD_W / 2, y_of(4))
    s += f'<path d="{spokes}" stroke="{LINE}" stroke-width="1.5" fill="none" stroke-opacity=".75"/>'
    for i in range(8):                                   # docks of the coefficients
        s += (f'<rect x="{n(DOCK - CARD_W / 2)}" y="{n(y_of(i) - CARD_H / 2)}" width="{CARD_W}" height="{CARD_H}" rx="9" fill="none" stroke="{LINE}" '
              f'stroke-width="1.5" stroke-dasharray="4 4"/>')
        s += text(DOCK + CARD_W / 2 + 10, y_of(i) - 6, f"X{i}", 15, INK2, 600)
    sc.static(s)


def _spoke(x0, y0, x1, y1) -> str:
    m = (x0 + x1) / 2
    return f"M{n(x0)} {n(y0)}C{n(m)} {n(y0)} {n(m)} {n(y1)} {n(x1)} {n(y1)}"


def _bypass(x0, y0, x1, y1) -> str:
    """Way of a word that passes the stage: around the unit when the lane is near it."""
    m, dy = (x0 + x1) / 2, 0
    if abs(y0 - MID) < 60:
        dy = 44 if y0 > MID else -44
    return f"M{n(x0)} {n(y0)}Q{n(m)} {n(y0 + 2 * dy)} {n(x1)} {n(y1)}"


def _over(x0, y0, x1, y1) -> str:
    return f"M{n(x0)} {n(y0)}C{n(x0 + 150)} {n(y0)} {n(x1 - 60)} {n(y0 + 40)} {n(x1)} {n(y1)}"


def _curve(p0, p1, p2, p3, k: int = 6):
    out = []
    for i in range(1, k + 1):
        t = i / k
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
        out.append((t, tuple(a * u + b * v + c * w + d * z for u, v, w, z in zip(p0, p1, p2, p3))))
    return out


def _fly(a, b, t0, t1, via=None):
    """Keys of a flight from a to b along the drawn spoke."""
    if via == "over":
        c1, c2 = (a[0] + 150, a[1]), (b[0] - 60, a[1] + 40)
    elif via is not None:
        c1 = c2 = via
        c1 = (a[0] + 2 / 3 * (via[0] - a[0]), a[1] + 2 / 3 * (via[1] - a[1]))
        c2 = (b[0] + 2 / 3 * (via[0] - b[0]), b[1] + 2 / 3 * (via[1] - b[1]))
    else:
        m = (a[0] + b[0]) / 2
        c1, c2 = (m, a[1]), (m, b[1])
    return [(t0, a, "lin")] + [(t0 + (t1 - t0) * t, p, "lin") for t, p in _curve(a, c1, c2, b)]


def _units(sc: Scene, tr: Trace, at, dur: float, last: int) -> None:
    """Adders and rotation unit: a dial with the eight phases of the stage controller, a glow when at work."""
    offs = {1: 0, 2: 3, 3: 8}
    for stage, x in UNIT.items():
        sc.static(_ring(stage))
        for t in range(last):
            u = tr.units[t].get(stage) if t < len(tr.units) else None
            if u is None:
                continue
            f = u[1].frame
            sc.actor(f'<circle r="78" fill="url(#g{f})"/>', pos=(x, MID), life=(at(t + .5), at(t + 1.25)),
                     opacity=[(at(t + .5), 0), (at(t + .68), 1, "o"), (at(t + 1.25), 0, "i")])
            sc.actor(f'<circle r="37" fill="{FRAME_DIM[f]}" stroke="{FRAME[f]}" stroke-width="2.5"/>', pos=(x, MID), life=(at(t + .5), at(t + 1.1)),
                     opacity=[(at(t + .5), 0), (at(t + .62), 1), (at(t + .9), 1), (at(t + 1.1), 0)])
        sc.static(_plus_minus(x))
        keys = []                                        # pointer of the phase counter
        for t in range(last + 1):
            ang = ((t - offs[stage]) * 45) - 90 + 22.5
            keys += [(at(t), ang, "o" if t else "cut"), (at(t + .8) if t < last else dur, ang, "lin")]
        sc.actor(f'<circle cx="46" r="5" fill="{INK}"/>', pos=(x, MID), rotate=keys)
    sc.static(_rotor() + _rotor_text())
    ang = TURN
    for t in range(last):
        u = tr.units[t].get(4) if t < len(tr.units) else None
        if u is None:
            continue
        _, k, p, _q = u
        f = p.frame
        label, deg = ang[k]
        body = (f'<circle r="26" fill="url(#g{f})"/><path d="M0 -15V15" stroke="{FRAME[f]}" stroke-width="3.5"/>'
                f'<circle cy="-15" r="7" fill="{FRAME[f]}"/><circle cy="15" r="7" fill="{FRAME[f]}"/>')
        y = MID + 6
        sc.actor(body, pos=[(at(t + .72), (ROT[0] - 14, y)), (at(t + 1), (ROT[0], y)), (at(t + 1.45), (ROT[0], y)), (at(t + 2), (ROT[1], y)),
                            (at(t + 2.45), (ROT[1], y)), (at(t + 3), (ROT[2], y)), (at(t + 3.25), (ROT[2], y))],
                 rotate=[(at(t + 1.45), 0), (at(t + 2.6), deg)], life=(at(t + .72), at(t + 3.32)),
                 opacity=[(at(t + .72), 0), (at(t + .95), 1), (at(t + 3.15), 1), (at(t + 3.32), 0)])
        sc.actor(text(0, 0, label, 16, FRAME[f], 700, "middle", SANS), pos=(ROT[1], MID + 50), life=(at(t + 1.5), at(t + 2.6)),
                 opacity=[(at(t + 1.5), 0), (at(t + 1.7), 1), (at(t + 2.4), 1), (at(t + 2.6), 0)])


def _ring(stage: int) -> str:
    """Adder pair of a stage: the ring shows the eight phases of its controller, bright when the adder works."""
    x = UNIT[stage]
    s = f'<circle cx="{x}" cy="{n(MID)}" r="37" fill="#0c1630" stroke="{LINE}" stroke-width="2"/>'
    for ph in range(8):
        busy = ph in BUTTERFLY[stage]
        s += _arc(x, MID, 46, ph * 45 - 90 + 4, 37, INK2 if busy else LINE, 5 if busy else 3)
    return s


def _plus_minus(x: float) -> str:
    return f'<path d="M{x - 13} {n(MID - 8)}h26M{x} {n(MID - 21)}v26M{x - 13} {n(MID + 17)}h26" stroke="{INK}" stroke-width="4.5" stroke-linecap="round" fill="none"/>'


def _rotor() -> str:
    x0, x1 = ROT[0] - 26, ROT[2] + 26
    return (f'<rect x="{x0}" y="{n(MID - 62)}" width="{x1 - x0}" height="124" rx="22" fill="#0c1630" stroke="#ffb454" stroke-width="2.2"/>'
            + _swirl((x0 + x1) / 2, MID - 34, 13))


def _rotor_text() -> str:
    x = (ROT[0] + ROT[2]) / 2
    s = "".join(f'<circle cx="{v}" cy="{n(MID + 6)}" r="3" fill="{DOT}"/>' for v in ROT)
    return s + text(x, MID + 84, "one rotation unit", 15, "#ffcb85", 600, "middle") + text(x, MID + 103, "for three angles", 15, INK2, 400, "middle")


def _arc(cx, cy, r, a0, sweep, color, width) -> str:
    p = [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))) for a in (a0, a0 + sweep)]
    return (f'<path d="M{n(p[0][0])} {n(p[0][1])}A{r} {r} 0 0 1 {n(p[1][0])} {n(p[1][1])}" stroke="{color}" stroke-width="{width}" '
            f'fill="none" stroke-linecap="round"/>')


def _swirl(cx, cy, r) -> str:
    a = [math.radians(v) for v in (-60, 235)]
    x0, y0, x1, y1 = cx + r * math.cos(a[0]), cy + r * math.sin(a[0]), cx + r * math.cos(a[1]), cy + r * math.sin(a[1])
    return (f'<path d="M{n(x0)} {n(y0)}A{r} {r} 0 1 1 {n(x1)} {n(y1)}" stroke="#ffb454" stroke-width="3" fill="none" stroke-linecap="round"/>'
            f'<path d="M{n(x1 - 7)} {n(y1 + 1)}L{n(x1 + 5)} {n(y1 - 7)}L{n(x1 + 5)} {n(y1 + 6)}Z" fill="#ffb454"/>')


def _words(sc: Scene, tr: Trace, at, nf: int) -> None:
    for f in range(nf):
        col = FRAME[f % 3]
        for stage in range(5):
            for i in range(8):
                w = tr.word(f, stage, i)
                y = y_of(i)
                rec = w.recipe
                val = tr.real(w)
                if stage < 4:
                    pl = places(tr, w)
                    enter = _origin(tr, w)
                    leave = _target(tr, w)
                    keys = _fly(enter[0], (pl[0][1], y), at(w.born - 1 + enter[1]), at(w.born), enter[2])
                    for c, x in pl[1:]:
                        keys += [(at(c - 1 + .45), keys[-1][1], "lin"), (at(c), (x, y), "io")]
                    end = at(w.used + leave[1])
                    keys += _fly((pl[-1][1], y), leave[0], at(w.used + .34), end, leave[2])
                    t0, t1 = at(w.born - 1 + enter[1]), at(w.used + .34)
                    a, b = at(w.born - .22), at(w.used + .50)
                    small = actor(dot(col), opacity=[(a, 1, "lin"), (at(w.born), 0, "lin"), (t1, 0, "lin"), (b, 1, "lin")])
                    big = actor(card(rec, val, col), life=(at(w.born - .35), at(w.used + .56)),
                                scale=[(at(w.born - .35), .25), (at(w.born), 1, "o"), (t1, 1, "lin"), (at(w.used + .56), .2, "i")],
                                opacity=[(at(w.born - .35), 0), (at(w.born - .12), 1), (at(w.used + .42), 1), (at(w.used + .56), 0)])
                    sc.actor(small, big, pos=keys, life=(t0, end))
                else:
                    out = w.used                          # clock in which the coefficient is at the output
                    gone = at(out + 8) if f + 1 < nf else sc.dur
                    (x0, yy, start, via), end = _to_dock(w)
                    t0, dock = at(start), (DOCK, y)
                    fly = _fly((x0, yy), (DOCK - CARD_W / 2, y), t0, at(end), via)
                    sc.actor(dot(col), pos=fly, life=(t0, fly[-1][0]))
                    ready = fly[-1][0]
                    # standby in the output registers, then the coefficient leaves
                    if ready < at(out) - 1e-6:
                        sc.actor(card(rec, val, FRAME_DIM[f % 3], number=False), pos=dock, life=(ready, at(out)))
                    sc.actor(f'<circle r="58" fill="url(#g{f % 3})"/>', pos=dock, life=(at(out), at(out + .9)), opacity=[(at(out), .95), (at(out + .9), 0, "i")])
                    sc.actor(card(rec, val, col, number=False), pos=dock, life=(at(out), gone), scale=[(at(out), 1.18), (at(out + .5), 1, "o")])
                    sc.actor(text(0, 0, fmt(val), 19, col, 700, "start", MONO), pos=(DOCK + CARD_W / 2 + 10, y + 15), life=(at(out), gone))


def _to_dock(w):
    """Way of a coefficient: (x, y, clock of departure, path), clock of arrival."""
    if w.index in (0, 4):                                 # passes the rotation unit
        return (GATE[3], y_of(0 if w.index == 0 else 1), w.used - .66, "over" if w.index == 4 else None), w.used
    done = {2: 19, 6: 19, 1: 20, 7: 20, 3: 22, 5: 22}[w.index] + 8 * w.frame
    return (ROT[2] + 14, MID, done - .72, None), done


def _origin(tr: Trace, w):
    """(place, fraction of the clock, control point) from which a word comes."""
    y = y_of(w.index)
    if w.stage == 0:
        return (TILE + 22, y), .45, None
    if len(w.parents) == 1:                               # the second half of the way around the unit
        a, b = GATE[w.stage - 1], places(tr, w)[0][1]
        return (a + 8, y), .52, ((a + b) / 2, y + (88 if 0 < y - MID < 60 else -88 if -60 < y - MID < 0 else 0))
    late = w.born - 1 - max(p.used for p in w.parents)    # x'0 and x'7 leave the adder together
    return (UNIT[w.stage], MID), .62 - max(late, 0), None


def _target(tr: Trace, w):
    """(place, fraction of the clock, control point) to which a word goes from its gate."""
    y = y_of(w.index)
    s = w.stage + 1
    if s <= 3 and w.index in {1: (), 2: (4, 7), 3: (3, 6)}[s]:
        return (GATE[w.stage] + 8, y), .52, None
    if s <= 3:
        return (UNIT[s], MID), .66, None
    if w.index in (0, 1):
        return (GATE[3] + 4, y), .36, None
    return (ROT[0] - 18, MID), .74, None


def _tiles(sc: Scene, tr: Trace, frames, at, nf: int, dur: float) -> None:
    """The eight pixels of the frame that is entering."""
    for f in range(nf):
        t0 = at(8 * f - .9) if f else 0.0
        t1 = at(8 * f + 7.1) if f + 1 < nf else dur
        for i in range(8):
            g = int(frames[f][i]) + 128
            y = y_of(i)
            sent = at(8 * f + i - .45)
            s = (f'<rect x="-19" y="-19" width="38" height="38" rx="7" fill="rgb({g},{g},{g})" stroke="{FRAME[f % 3]}" stroke-width="2.4"/>')
            sc.actor(s, pos=(TILE, y), life=(t0, t1), opacity=[(sent, 1), (at(8 * f + i + .1), .28)])


def _header(sc: Scene, at, last: int, dur: float, nf: int) -> None:
    sc.static(text(40, 50, "An 8-point DCT, clock by clock", 31, INK, 700))
    cap = [(0, 7, "One sample enters per clock. x0 waits seven clocks for its partner x7."),
           (7, 10, "The partners meet in one adder pair: a sum and a difference go on."),
           (10, 15, "Two more stages mix them further. The bars show which samples a word holds."),
           (15, 19, "One rotation unit turns pairs of words into cosines."),
           (19, 27, "19 clocks after x0 the first coefficient leaves, then one per clock."),
           (27, 99, "The next frames follow without a gap.")]
    for a, b, s in cap:
        t0, t1 = (at(a) if a else 0.0), (at(b) if b < last else dur)
        sc.actor(text(40, 82, s, 20, "#c9d6f2", 400), life=(t0, t1), opacity=[(t0, 0 if a else 1), (min(t0 + .3, t1), 1)])
    sc.static(text(1262, 58, "clock", 20, INK2, 500, "end"))
    for t in range(last):
        t0, t1 = (at(t) if t else 0.0), (at(t + 1) if t + 1 < last else dur)
        sc.actor(text(1360, 64, f"{t}", 52, INK, 700, "end", MONO), life=(t0, t1))


def _timeline(sc: Scene, at, last: int, dur: float, nf: int) -> None:
    x0, x1, y = 176, 726, H - 98
    p = (x1 - x0) / last
    s = text(x0 - 14, y + 13, "samples in", 16, INK2, 500, "end") + text(x0 - 14, y + 43, "coefficients out", 16, INK2, 500, "end")
    for row in (0, 1):
        s += f'<rect x="{x0}" y="{y + 30 * row}" width="{x1 - x0}" height="16" rx="8" fill="{PANEL}"/>'
    for c in range(0, last + 1):
        s += f'<path d="M{n(x0 + p * c)} {y + 52}v{5 if c % 8 else 10}" stroke="{DOT}" stroke-width="1.5"/>'
    s += _legend(792, y + 24)
    sc.static(s)
    for f in range(nf):
        for row, off in ((0, 8 * f), (1, 19 + 8 * f)):
            a = at(off)
            keys = [(a, (.001, 1), "cut")] + [(at(off + c), (c / 8, 1), "lin") for c in range(1, 9)]
            sc.actor(f'<rect width="{n(8 * p - 3)}" height="16" rx="8" fill="{FRAME[f % 3]}"/>', pos=(x0 + p * off + 1.5, y + 30 * row), scale=keys, life=(a, dur + 1))
    a, m = at(19.2), x0 + p * 9.5
    sc.actor(f'<path d="M{n(x0 + 2)} {y + 38}H{n(x0 + 19 * p - 4)}M{n(x0 + 10)} {y + 33}l-8 5l8 5M{n(x0 + 19 * p - 12)} {y + 33}l8 5l-8 5" stroke="{INK}" '
             f'stroke-width="1.6" fill="none"/><rect x="{n(m - 46)}" y="{y + 28}" width="92" height="20" fill="{PANEL}"/>'
             + text(m, y + 44, "19 clocks", 17, INK, 600, "middle"), life=(a, dur + 1), opacity=[(a, 0), (a + .4, 1)])
    keys = [(at(0), (x0, y - 8), "cut")] + [(at(c), (x0 + p * c, y - 8), "lin") for c in range(1, last + 1)]
    sc.actor(f'<path d="M0 0V60" stroke="{INK}" stroke-width="2.4"/><circle r="4.5" fill="{INK}"/>', pos=keys)


def _legend(x: float, y: float) -> str:
    """How to read a card and the ring around an adder."""
    s = f'<g transform="translate({x + 31} {y})">{card(np.array([0, 1, -1, 0, 0, 1, -1, 0.0]), 14, "#c9d6f2")}</g>'
    s += text(x + 74, y - 13, "bars: the samples in a word,", 16, "#c9d6f2") + text(x + 74, y + 8, "added (up) or subtracted (down)", 16, "#c9d6f2")
    s += text(x + 74, y + 29, "number: its value now", 16, "#c9d6f2")
    cx = x + 372
    for ph in range(8):
        s += _arc(cx, y, 21, ph * 45 - 90 + 5, 35, INK2 if ph in BUTTERFLY[1] else LINE, 4 if ph in BUTTERFLY[1] else 2.6)
    s += f'<circle cx="{cx + 21 * math.cos(math.radians(-22))}" cy="{n(y + 21 * math.sin(math.radians(-22)))}" r="4" fill="{INK}"/>'
    s += text(cx + 36, y - 3, "ring: the 8 clocks of a", 16, "#c9d6f2") + text(cx + 36, y + 18, "frame, bright = busy", 16, "#c9d6f2")
    return s
