// Streams the 8 x 8 blocks of a picture through pdct8_2d, one pixel per clock.
//   ./sim <W> <blocks in: int8, 64 per block, raster order> <coefficients out: int32> <latency>
// The coefficients leave in the order of the hardware: v outer, u inner.  Prints the clocks used.
#include "Vpdct8_2d.h"
#include "verilated.h"
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

int main(int argc, char **argv) {
    const int W = atoi(argv[1]);
    const long lat = atol(argv[4]);
    FILE *f = fopen(argv[2], "rb");
    std::vector<int8_t> in;
    int8_t tmp[65536];
    size_t n;
    while ((n = fread(tmp, 1, sizeof tmp, f)) > 0) in.insert(in.end(), tmp, tmp + n);
    fclose(f);
    std::vector<int32_t> out;
    out.reserve(in.size());
    Vpdct8_2d t;
    t.rst = 1; t.in_valid = 0; t.in_data = 0;
    for (int i = 0; i < 3; i++) { t.clk = 0; t.eval(); t.clk = 1; t.eval(); }
    t.rst = 0;
    const int32_t H = 1 << (W - 1);
    long clocks = 0, first = -1, index_errors = 0;
    for (size_t i = 0; i < in.size() + lat; i++) {
        t.in_valid = 1;
        t.in_data = i < in.size() ? (uint8_t)in[i] : 0;
        t.clk = 0; t.eval();
        if (t.out_valid) {
            if (first < 0) first = clocks;
            const size_t k = out.size() % 64;
            index_errors += t.out_u != k % 8 || t.out_v != k / 8;
            int32_t y = t.out_data & (2 * H - 1);
            out.push_back(y >= H ? y - 2 * H : y);
        }
        t.clk = 1; t.eval(); clocks++;
    }
    f = fopen(argv[3], "wb");
    fwrite(out.data(), 4, out.size(), f);
    fclose(f);
    printf("%ld %ld %zu %ld\n", clocks, first, out.size(), index_errors);
    return index_errors != 0 || out.size() != in.size();
}
