// ============================================================================
// tb_pdct_stream.cpp -- C-simulation test bench of pdct8_top / pdct2d_top
//   tb_pdct_stream <vectors dir> <set> [first_out_clock]
// Streams <set>_stim.hex through the kernel (one word per clock, paused clocks
// included) and compares every valid output with <set>_expect.hex, the index
// sequence and the clock of the first output.  Built with -DPDCT_2D for the
// 2-D kernel.
// ============================================================================
#include <cstdio>
#include <cstdlib>
#include <string>
#include "pdct_hls.h"
#include "tb_common.h"

int main(int argc, char **argv) {
    const std::string dir = argc > 1 ? argv[1] : "vectors";
#ifdef PDCT_2D
    const std::string set = argc > 2 ? argv[2] : "d2_paper_w12";
    const int IDX_BITS = 6;
#else
    const std::string set = argc > 2 ? argv[2] : "p8_paper_w12";
    const int IDX_BITS = 3;
#endif
    const long first_expected = argc > 3 ? std::atol(argv[3]) : -1;
    const std::vector<long long> stim = tb::read_hex(dir + "/" + set + "_stim.hex", 9, false);
    const std::vector<long long> expv = tb::read_hex(dir + "/" + set + "_expect.hex", PDCT_W, true);
    hls::stream<in9_t> in;
#ifdef PDCT_2D
    hls::stream<out2d_t> out;
#else
    hls::stream<out8_t> out;
#endif
    for (size_t i = 0; i < stim.size(); i++) in.write(in9_t((unsigned long long)stim[i]));
#ifdef PDCT_2D
    pdct2d_top(in, out, (int)stim.size(), true);
#else
    pdct8_top(in, out, (int)stim.size(), true);
#endif
    long n = 0, errors = 0, first = -1;
    for (size_t c = 0; c < stim.size(); c++) {
        const unsigned long long o = (unsigned long long)(long long)out.read();
        if (!((o >> (PDCT_W + IDX_BITS)) & 1ull)) continue;
        if (first < 0) first = (long)c;
        const long long y = tb::sext(o, PDCT_W);
        const long idx = (long)((o >> PDCT_W) & ((1ull << IDX_BITS) - 1));
        if (n >= (long)expv.size()) { errors++; continue; }
        if (y != expv[n]) {
            if (errors < 10) std::printf("MISMATCH #%ld (clock %zu): got %lld, expected %lld\n", n, c, y, expv[n]);
            errors++;
        }
        if (idx != n % (1L << IDX_BITS)) errors++;
        n++;
    }
    if (n != (long)expv.size()) {
        std::printf("ERROR: %ld outputs, expected %zu\n", n, expv.size());
        errors++;
    }
    if (first_expected >= 0 && first != first_expected) {
        std::printf("LATENCY ERROR: first output at clock %ld, expected %ld\n", first, first_expected);
        errors++;
    }
    if (errors == 0)
        std::printf("PASS: %s W=%d MODE=%d -- %ld words bit-exact, first output at clock %ld\n",
                    set.c_str(), PDCT_W, PDCT_MODE, n, first);
    else
        std::printf("FAIL: %s -- %ld errors\n", set.c_str(), errors);
    return errors ? 1 : 0;
}
