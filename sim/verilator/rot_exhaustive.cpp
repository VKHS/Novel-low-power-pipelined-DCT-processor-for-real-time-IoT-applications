// Exhaustive check of a rotation unit: every pair of W-bit operands, every output.
//
// The reference is written straight from Figs. 5 and 6 of the paper with 64-bit integers: radius
// scale-up U, rotation by the Gaussian integer a + j b, radius scale-down D with the output sign,
// one rounding (half to even) by S bits.  It shares no code and no constants file with the design.
//   ./sim <W> <MODE> <PIPE> [step]        prints: <pairs> <outputs compared> <mismatches>
#include "verilated.h"
#ifdef FIG5
#include "Vrot_fig5.h"
typedef Vrot_fig5 Dut;
#else
#include "Vrot_folded.h"
typedef Vrot_folded Dut;
#endif
#include <cstdint>
#include <cstdio>
#include <cstdlib>
typedef long long ll;

struct Rot { ll u, a, b, dre, dim; };
//                    U * 2^G    a     b    D_re * 2^E   D_im * 2^E
static const Rot PAPER[4] = {{0, 0, 0, 0, 0},                  // G = 5, E = 13
    {16 + 4,          10,  -2,   1024 + 256,       -(1024 + 256)},
    {16 + 8 + 2 + 1,  50,  21, -(256 - 2 - 1),     -(256 - 2 - 1)},
    {8 + 4 + 2 + 1,   50,  33,   256 + 32 + 4,      256 + 32 + 4}};
static const Rot FINE[4] = {{0, 0, 0, 0, 0},                   // G = 9, E = 15
    {4, 191, -38,   16384 + 4096 + 1024 + 32 + 2, -(16384 + 4096 + 1024 + 32 + 2)},
    {2, 268, 111, -(32768 + 8192 - 64 + 1),       -(32768 + 8192 - 64 + 1)},
    {1, 431, 288,   32768 - 512 + 128 - 16 - 2,     32768 - 512 + 128 - 16 - 2}};

static ll half_even(ll z, int s) {
    ll q = z >> s, r = z - (q << s), h = 1LL << (s - 1);
    return q + ((r > h) || (r == h && (q & 1)));
}
static void rotate(int mode, int k, ll p, ll q, ll &re, ll &im) {
    const Rot &r = mode ? FINE[k] : PAPER[k];
    const int S = mode ? 24 : 18;
    const ll P = r.u * p, Q = r.u * q;
    re = half_even(r.dre * (r.a * P - r.b * Q), S);
    im = half_even(r.dim * (r.b * P + r.a * Q), S);
}

int main(int argc, char **argv) {
    const int W = atoi(argv[1]), mode = atoi(argv[2]), pipe = atoi(argv[3]);
    const ll step = argc > 4 ? atoll(argv[4]) : 1, H = 1LL << (W - 1), M = (1LL << W) - 1;
    Dut t;
    ll pairs = 0, n = 0, bad = 0;
    auto tick = [&]() { t.clk = 0; t.eval(); t.clk = 1; t.eval(); };
    t.rst = 1; tick(); tick(); t.rst = 0;
    const int DEPTH = 32;
#ifdef FIG5
    ll er[DEPTH], ei[DEPTH]; ll clk = 0;
    const int lat = 3;
    for (int k = 1; k <= 3; k++)
        for (ll a = -H; a < H; a += step) for (ll b = -H; b < H; b += step) {
            rotate(mode, k, a, b, er[clk % DEPTH], ei[clk % DEPTH]);
            t.k = k; t.re = a & M; t.im = b & M;
            tick(); clk++;
            if (clk >= lat) {
                n += 2;
                bad += ((er[(clk - lat) % DEPTH] ^ t.x_re) & M) != 0;
                bad += ((ei[(clk - lat) % DEPTH] ^ t.x_im) & M) != 0;
            }
            pairs += k == 1;
        }
#else
    // output o: which rotation output it is, and how its operands arrive (A, B; the words of the
    // compact pipeline that are differences are negated, so the unit returns the true output)
    ll e[DEPTH]; ll clk = 0;
    const int lat = 4 + pipe;
    for (ll a = -H; a < H; a += step) for (ll b = -H; b < H; b += step) {
        pairs++;
        for (int i = 0; i < 8; i++) {
            t.eval();
            const int o = (t.c + 4) & 7;
            ll re = 0, im = 0, x = 0;
            switch (o) {
                case 0: case 4: x = a; break;                                     // X0, X4 pass
                case 1: rotate(mode, 1, -b, -a, re, im); x = re; break;           // A = -x2, B = -x5
                case 7: rotate(mode, 1, -a, -b, re, im); x = im; break;           // A = -x5, B = -x2
                case 2: rotate(mode, 2, -a,  b, re, im); x = re; break;           // A = -x3, B =  x6
                case 6: rotate(mode, 2, -b,  a, re, im); x = im; break;           // A =  x6, B = -x3
                case 3: rotate(mode, 3, -a, -b, re, im); x = re; break;           // A = -x7, B = -x4
                case 5: rotate(mode, 3, -b, -a, re, im); x = im; break;           // A = -x4, B = -x7
            }
            e[clk % DEPTH] = x;
            t.a = a & M; t.b = b & M;
            tick(); clk++;
            if (clk >= lat) { n++; bad += ((e[(clk - lat) % DEPTH] ^ t.y) & M) != 0; }
        }
    }
#endif
    printf("%lld %lld %lld\n", pairs, n, bad);
    return bad != 0;
}
