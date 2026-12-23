// Random stress run of both architectures against the integer reference (reference.h).
//
// Frames of six kinds (uniform, extreme values, small noise, constant, ramp, impulses), the input
// paused with a probability that changes every 512 clocks, and a reset at random moments, also in
// the middle of a frame.  Checked in every clock: out_valid, the word, the output index.
//   ./sim <W> <MODE> <PIPE> <frames> <seed>     prints one JSON object
#include "verilated.h"
#ifdef TWOD
#include "Vstress_2d.h"
typedef Vstress_2d Dut;
static const int N = 64, LAT = 103, PER_PIPE = 2;
#else
#include "Vstress_core.h"
typedef Vstress_core Dut;
static const int N = 8, LAT = 19, PER_PIPE = 1;
#endif
#include "reference.h"
#include <cstdio>
#include <cstdlib>
#include <random>
typedef long long ll;

int main(int argc, char **argv) {
    const int W = atoi(argv[1]), mode = atoi(argv[2]), pipe = atoi(argv[3]);
    const ll frames = atoll(argv[4]);
    std::mt19937_64 rng(strtoull(argv[5], 0, 10));
    auto below = [&](unsigned n) { return (unsigned)(rng() % n); };
    const ll M = (1LL << W) - 1;
    const int RING = 256;
    static ll expect[RING][64];
    ll buf[64], fr[64];
    Dut t;
    ll clocks = 0, paused = 0, resets = 0, compared = 0, bad = 0, bad_valid = 0, done = 0, kinds[6] = {0};
    ll e = 0;                                   // enabled clocks since reset
    unsigned p_pause = 0;                       // out of 100
    auto make = [&]() {
        const int kind = below(6);
        kinds[kind]++;
        const int c = (int)below(256) - 128, s = (int)below(33) - 16;
        for (int i = 0; i < N; i++) {
            int v = 0;
            switch (kind) {
                case 0: v = (int)below(256) - 128; break;
                case 1: v = below(2) ? 127 : -128; break;
                case 2: v = c + (int)below(9) - 4; break;
                case 3: v = c; break;
                case 4: v = c + s * (i % 8); break;
                default: v = below(8) == 0 ? (int)below(256) - 128 : 0;
            }
            fr[i] = v < -128 ? -128 : (v > 127 ? 127 : v);
        }
    };
    auto tick = [&]() { t.clk = 0; t.eval(); t.clk = 1; t.eval(); clocks++; };
    t.rst = 1; t.in_valid = 0; t.in_data = 0; tick(); tick(); t.rst = 0;
    while (done < frames) {
        if (clocks % 512 == 0) { static const unsigned P[5] = {0, 0, 10, 50, 90}; p_pause = P[below(5)]; }
        if (below(20000) == 0) {                // reset, sometimes with the enable high
            t.rst = 1; t.in_valid = below(2); t.in_data = below(256);
            for (int i = 1 + below(3); i > 0; i--) tick();
            t.rst = 0; e = 0; resets++;
        }
        const bool en = below(100) >= p_pause;
        t.in_valid = en;
        if (e % N == 0 && en) { make(); for (int i = 0; i < N; i++) buf[i] = fr[i]; }
        t.in_data = (en ? buf[e % N] : (ll)below(256)) & 255;
        t.clk = 0; t.eval();                    // outputs of this clock, before the edge
        for (int a = 0; a < 2; a++) {
            const ll lat = LAT + (a ? PER_PIPE * pipe : 0);
            const bool ev = en && e >= lat;
            const bool v = a ? t.v1 : t.v0;
            if (v != ev) { bad_valid++; continue; }
            if (ev) {
                const ll n = e - lat;
                const ll y = a ? t.y1 : t.y0;
                const int k = a ? t.k1 : t.k0;
                compared++;
                if (((y ^ expect[(n / N) % RING][n % N]) & M) || k != n % N) bad++;
            }
        }
        if (en && e % N == N - 1) {             // frame complete: expected words
#ifdef TWOD
            ref::dct8x8(buf, expect[(e / N) % RING], W, mode);
#else
            ref::dct8(buf, expect[(e / N) % RING], W, mode);
#endif
            done++;
        }
        t.clk = 1; t.eval(); clocks++;
        if (en) e++; else paused++;
    }
    printf("{\"frames\": %lld, \"clocks\": %lld, \"paused_clocks\": %lld, \"resets\": %lld, \"words_compared\": %lld, "
           "\"word_mismatches\": %lld, \"valid_mismatches\": %lld, \"frames_by_kind\": [%lld, %lld, %lld, %lld, %lld, %lld]}\n",
           done, clocks, paused, resets, compared, bad, bad_valid, kinds[0], kinds[1], kinds[2], kinds[3], kinds[4], kinds[5]);
    return bad || bad_valid;
}
