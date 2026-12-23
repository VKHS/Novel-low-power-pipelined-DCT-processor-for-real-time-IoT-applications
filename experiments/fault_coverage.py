#!/usr/bin/env python3
"""Stuck-at fault coverage of the vector sets and of the on-chip self-test.

Yosys maps the core to two-input gates, multiplexers and flip-flops.  This script turns the
netlist into C++ in which every net is a 64-bit word: bit 0 is the fault-free machine, bits 1-63
carry one fault each (parallel fault simulation).  Every gate output, flip-flop output and input
pin gets a stuck-at-0 and a stuck-at-1 fault.  Three tests are applied:

    vectors    the p8 vector set of the word length, as the test bench applies it (paused input
               included); a fault is found when out_valid, or a valid word or its index, differs
    self-test  the stimulus of pdct8_selftest; a fault is found when the signature differs or
               the run does not end
    random     200,000 clocks of random samples, pauses and resets, outputs observed in every clock

    python3 experiments/fault_coverage.py            # -> results/fault_coverage.json
    python3 experiments/fault_coverage.py --quick
"""
from __future__ import annotations

import json
import re
import sys

from common import BUILD, ROOT, args, need, rtl, run, versions, write


def netlist(w: int, mode: int, arch: int, pipe: int) -> dict:
    need("yosys")
    BUILD.mkdir(parents=True, exist_ok=True)
    out = BUILD / f"gates_w{w}_m{mode}_a{arch}_p{pipe}.json"
    script = (f"read_verilog {' '.join(str(p) for p in rtl())}; "
              f"chparam -set W {w} -set MODE {mode} -set ARCH {arch} -set PIPE {pipe} pdct8_core; "
              f"synth -flatten -top pdct8_core; abc -g AND,OR,XOR,MUX; opt_clean; write_json {out}")
    run(["yosys", "-q", "-p", script])
    return json.loads(out.read_text())["modules"]["pdct8_core"]


GATE = {"$_AND_": "{A} & {B}", "$_OR_": "{A} | {B}", "$_XOR_": "{A} ^ {B}", "$_NOT_": "~{A}",
        "$_MUX_": "({A} & ~{S}) | ({B} & {S})"}


def to_cpp(m: dict) -> tuple[str, list]:
    """Levelised C++ of the netlist and the list of fault sites (net number, name)."""
    drv, ffs, comb = {}, [], []
    for name, c in m["cells"].items():
        q = c["connections"].get("Y") or c["connections"]["Q"]
        drv[q[0]] = name
        (comb if c["type"] in GATE else ffs).append((name, c))
    names = {}
    for n, v in m["netnames"].items():
        for i, b in enumerate(v["bits"]):
            if b not in names or v.get("hide_name", 0) == 0:
                names[b] = f"{n}[{i}]" if len(v["bits"]) > 1 else n
    ports = {p: v["bits"] for p, v in m["ports"].items()}
    lit = lambda b: "0ULL" if b in ("0", "x") else ("~0ULL" if b == "1" else f"n[{b}]")   # noqa: E731
    order, seen = [], set()
    cell = {c["connections"]["Y"][0]: c for _, c in comb}

    def visit(root):
        stack = [(root, False)]
        while stack:
            b, ready = stack.pop()
            if ready:
                order.append(b)
                continue
            if b in seen or b not in cell:
                continue
            seen.add(b)
            stack.append((b, True))
            stack += [(x[0], False) for p, x in cell[b]["connections"].items() if p != "Y" and x[0] not in seen]
    for b in cell:
        visit(b)
    sites = [b for p in ("rst", "in_valid", "in_data") for b in ports[p]]
    lines = ["static inline void inputs() {"] + [f"  F({b});" for b in sites] + ["}", "static void comb() {"]
    for b in order:
        c = cell[b]
        e = GATE[c["type"]].format(**{p: lit(x[0]) for p, x in c["connections"].items()})
        lines.append(f"  n[{b}] = {e}; F({b});")
        sites.append(b)
    lines += ["}", "static void edge() {"]
    nxt = []
    for name, c in ffs:
        t, k = c["type"], c["connections"]
        q, d = k["Q"][0], lit(k["D"][0])
        r = re.fullmatch(r"\$_(S?)DFF(C?)(E?)_P(P?)([01]?)(P?)_", t)
        if not r:
            raise SystemExit(f"flip-flop type {t}")
        sync, ce_first, has_e, _, rv, _ = r.groups()
        v = d
        if has_e and ce_first:                    # $_SDFFCE_: the enable also gates the reset
            v = f"({d} & ~{lit(k['R'][0])})" if rv == "0" else f"({d} | {lit(k['R'][0])})"
            v = f"({v} & {lit(k['E'][0])}) | (n[{q}] & ~{lit(k['E'][0])})"
        else:
            if has_e:
                v = f"({d} & {lit(k['E'][0])}) | (n[{q}] & ~{lit(k['E'][0])})"
            if sync:
                v = f"({v}) & ~{lit(k['R'][0])}" if rv == "0" else f"({v}) | {lit(k['R'][0])}"
        nxt.append((q, v))
        sites.append(q)
    lines += [f"  const uint64_t t{i} = {v};" for i, (_, v) in enumerate(nxt)]
    lines += [f"  n[{q}] = t{i}; F({q});" for i, (q, _) in enumerate(nxt)] + ["}"]
    size = max([b for b in list(drv) + sites if isinstance(b, int)]) + 1
    arr = lambda n, p: f"static const int {n}[] = {{{', '.join(str(b) if isinstance(b, int) else '-1' for b in ports[p])}}};"  # noqa: E731
    head = ["#include <cstdint>", f"static uint64_t n[{size}], sa0[{size}], sa1[{size}];",
            "#define F(b) n[b] = (n[b] & ~sa0[b]) | sa1[b]",
            arr("P_DATA", "in_data"), arr("P_OUT", "out_data"), arr("P_IDX", "out_index"),
            f"static const int P_RST = {ports['rst'][0]}, P_VALID = {ports['in_valid'][0]}, P_OV = {ports['out_valid'][0]};",
            f"static const int W = {len(ports['out_data'])}, N_SITES = {len(sites)};",
            f"static const int SITE[] = {{{', '.join(map(str, sites))}}};"]
    return "\n".join(head + lines) + "\n", [names.get(b, str(b)) for b in sites]


HARNESS = r"""
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <random>
#include <string>
#include <vector>
typedef uint64_t u64;
struct In { int rst, valid, data; };
static u64 all(int b) { return b ? ~0ULL : 0ULL; }
static u64 rd(int b) { return b < 0 ? 0ULL : n[b]; }
static void apply(const In &i) {
    n[P_RST] = all(i.rst); n[P_VALID] = all(i.valid);
    for (int k = 0; k < 8; k++) n[P_DATA[k]] = all(i.data >> k & 1);
    inputs(); comb();
}
static u64 diff(int b) { const u64 v = rd(b); return v ^ all(v & 1); }     // machines that differ from machine 0
static u64 observe(bool always) {                                          // valid flag, word and index
    const u64 v = rd(P_OV);
    u64 d = diff(P_OV), w = 0;
    for (int k = 0; k < W; k++) w |= diff(P_OUT[k]);
    for (int k = 0; k < 3; k++) w |= diff(P_IDX[k]);
    return d | (always ? w : (w & all(v & 1)));
}
static void clear() { memset(n, 0, sizeof n); }
static u64 run_visible(const std::vector<In> &s, bool always) {
    clear(); u64 det = 0;
    for (size_t t = 0; t < s.size(); t++) { apply(s[t]); if (t >= 3 && !s[t].rst) det |= observe(always); edge(); }
    return det;
}
static u64 run_selftest(const std::vector<In> &s, long words) {             // bit-sliced CRC and word counter
    clear(); u64 sig[32] = {0}, cnt[14] = {0}, stop = 0;
    for (const In &i : s) {
        apply(i);
        if (!i.rst) {
            const u64 v = rd(P_OV) & ~stop, fb = sig[31];
            for (int k = 31; k >= 0; k--) {
                u64 x = (k ? sig[k - 1] : 0) ^ ((0x04C11DB7u >> k & 1) ? fb : 0);
                if (k < W) x ^= rd(P_OUT[k]); else if (k < W + 3) x ^= rd(P_IDX[k - W]);
                sig[k] = (x & v) | (sig[k] & ~v);
            }
            u64 c = v; for (int k = 0; k < 14; k++) { const u64 x = cnt[k] & c; cnt[k] ^= c; c = x; }
            stop = ~0ULL; for (int k = 0; k < 14; k++) stop &= ~(cnt[k] ^ all(words >> k & 1));
        }
        edge();
    }
    u64 det = ~stop;                                                        // the run does not end
    for (int k = 0; k < 32; k++) det |= sig[k] ^ all(sig[k] & 1);
    return det;
}
int main(int argc, char **argv) {                                           // files: vectors, self-test; random clocks
    std::vector<In> st[3]; long words = atol(argv[3]), rnd = atol(argv[4]);
    for (int f = 0; f < 2; f++) { std::ifstream in(argv[1 + f]); In i; while (in >> i.rst >> i.valid >> i.data) st[f].push_back(i); }
    std::mt19937 g(7);
    for (long t = 0; t < rnd; t++) { In i; i.rst = t < 3 || g() % 5000 == 0; i.valid = g() % 8 != 0;
        i.data = (g() % 4 == 0) ? (g() & 1 ? 0x7f : 0x80) : (g() & 255); st[2].push_back(i); }
    for (int first = 0; first < 2 * N_SITES; first += 63) {
        memset(sa0, 0, sizeof sa0); memset(sa1, 0, sizeof sa1);
        const int m = 2 * N_SITES - first < 63 ? 2 * N_SITES - first : 63;
        for (int j = 0; j < m; j++) { const int k = first + j; (k & 1 ? sa1 : sa0)[SITE[k / 2]] |= 1ULL << (j + 1); }
        const u64 a = run_visible(st[0], false), b = run_selftest(st[1], words), c = run_visible(st[2], true);
        for (int j = 0; j < m; j++) printf("%d %d %d\n", (int)(a >> (j + 1) & 1), (int)(b >> (j + 1) & 1), (int)(c >> (j + 1) & 1));
    }
}
"""


def stimuli(name: str, pipe: int):
    """Input files of the vector set and of the self-test (reset in the first three clocks)."""
    from pdct import bist
    lines = [int(v, 16) for v in (ROOT / "vectors" / f"{name}_stim.hex").read_text().split()]
    vec = ["1 0 0"] * 3 + [f"0 {v >> 8 & 1} {v & 255}" for v in lines] + ["0 1 0"] * pipe
    s, k, st = bist.SEED, 0, ["1 0 0"] * 3
    _, clocks = bist.stimulus()
    for _ in range(clocks + 200):                 # margin for a run that ends late
        go = int(s >> 20 != 0)
        v = s & 0xFF
        if (k >> 3) & 7 == 7:
            v = 0x80 if v & 0x80 else 0x7F
        st.append(f"0 {go} {v}")
        k += go
        s = bist.prbs_step(s)
    return vec, st


def main() -> int:
    a = args(__doc__)
    from pdct import bist
    rows = []
    cases = [(8, 0, 1, 0, "p8_paper_w8")] if a.quick else [
        (8, 0, 1, 0, "p8_paper_w8"), (8, 0, 0, 0, "p8_paper_w8"), (12, 0, 1, 0, "p8_paper_w12"), (12, 0, 1, 4, "p8_paper_w12"),
        (16, 1, 1, 0, "p8_fine_w16")]
    for w, mode, arch, pipe, name in cases:
        cpp, sites = to_cpp(netlist(w, mode, arch, pipe))
        tag = f"faults_w{w}_m{mode}_a{arch}_p{pipe}"
        src = BUILD / f"{tag}.cpp"
        src.write_text(cpp + HARNESS)
        run(["g++", "-O2", "-march=native", "-o", BUILD / tag, src])
        for f, lines in zip(("vec", "st"), stimuli(name, pipe)):
            (BUILD / f"{tag}.{f}").write_text("\n".join(lines) + "\n")
        out = run([BUILD / tag, BUILD / f"{tag}.vec", BUILD / f"{tag}.st", 8 * bist.FRAMES, 20_000 if a.quick else 200_000])
        det = [tuple(int(v) for v in ln.split()) for ln in out.stdout.splitlines()]
        assert len(det) == 2 * len(sites)
        anyd = sum(any(d) for d in det)
        never = [f"{sites[i // 2]} stuck at {i & 1}" for i, d in enumerate(det) if not any(d)]
        r = {"w": w, "mode": ("paper", "fine")[mode], "arch": ("fig5", "compact")[arch], "pipe": pipe, "vector_set": name,
             "sites": len(sites), "faults": len(det), "found_by_vectors": sum(d[0] for d in det),
             "found_by_selftest": sum(d[1] for d in det), "found_by_random": sum(d[2] for d in det),
             "found_by_any": anyd, "never_found": len(never), "examples_never_found": never[:12]}
        rows.append(r)
        print(f"W={w:2d} {r['mode']:5s} {r['arch']:7s} PIPE={pipe}: {len(det):,} faults; vectors {100 * r['found_by_vectors'] / len(det):.2f} %, "
              f"self-test {100 * r['found_by_selftest'] / len(det):.2f} %, any test {100 * anyd / len(det):.2f} %", flush=True)
        if a.quick:
            print("  never found:", "; ".join(never[:12]))
    write(a, "fault_coverage", {"tools": versions("yosys"), "random_clocks": 200_000, "rows": rows})
    return 0 if all(r["found_by_selftest"] > 0.85 * r["faults"] for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
