// ============================================================================
// pdct_top.cpp -- synthesis top functions (configuration: PDCT_W, PDCT_MODE)
// ============================================================================
#include "pdct_hls.h"

// 8-point pipeline: one loop iteration per clock.  Input word {in_valid, x};
// output word {out_valid, out_index, X} every clock (as the RTL ports).
void pdct8_top(hls::stream<in9_t> &in, hls::stream<out8_t> &out, int n_clocks, bool reset) {
#pragma HLS INTERFACE axis port=in
#pragma HLS INTERFACE axis port=out
#pragma HLS INTERFACE s_axilite port=n_clocks
#pragma HLS INTERFACE s_axilite port=reset
#pragma HLS INTERFACE s_axilite port=return
    static pdct::Pipe8<PDCT_W, PDCT_MODE> pipe;
    static ap_uint<3> index = 0;
    if (reset) {
        pipe.reset();
        index = 0;
    }
    for (int c = 0; c < n_clocks; c++) {
#pragma HLS PIPELINE II=1
        const in9_t w = in.read();
        const bool en = w[8];
        out8_t o = 0;
        if (en) {
            const int x = (int)(ap_int<8>)w.range(7, 0);
            bool valid;
            const ap_int<PDCT_W> y = pipe.step(ap_int<PDCT_W>(pdct::align(x, PDCT_W - 9)), valid);
            if (valid) {
                o = ((out8_t)1 << (PDCT_W + 3)) | ((out8_t)(int)index << PDCT_W) |
                    (out8_t)((long long)y & ((1LL << PDCT_W) - 1));
                index++;
            }
        }
        out.write(o);
    }
}

// 8 x 8 2-D processor: output word {out_valid, v, u, X(u, v)} every clock.
void pdct2d_top(hls::stream<in9_t> &in, hls::stream<out2d_t> &out, int n_clocks, bool reset) {
#pragma HLS INTERFACE axis port=in
#pragma HLS INTERFACE axis port=out
#pragma HLS INTERFACE s_axilite port=n_clocks
#pragma HLS INTERFACE s_axilite port=reset
#pragma HLS INTERFACE s_axilite port=return
    static pdct::Pipe2D<PDCT_W, PDCT_MODE> pipe;
    static ap_uint<6> index = 0;
    if (reset) {
        pipe.reset();
        index = 0;
    }
    for (int c = 0; c < n_clocks; c++) {
#pragma HLS PIPELINE II=1
        const in9_t w = in.read();
        const bool en = w[8];
        out2d_t o = 0;
        if (en) {
            bool valid;
            const ap_int<PDCT_W> y = pipe.step((int)(ap_int<8>)w.range(7, 0), valid);
            if (valid) {
                o = ((out2d_t)1 << (PDCT_W + 6)) | ((out2d_t)(int)index << PDCT_W) |
                    (out2d_t)((long long)y & ((1LL << PDCT_W) - 1));
                index++;
            }
        }
        out.write(o);
    }
}

// 16-point processor: frames of 16 samples in, 16 coefficients out.
void pdct16_top(hls::stream<ap_int<8> > &in, hls::stream<ap_int<PDCT_W> > &out, int n_frames) {
#pragma HLS INTERFACE axis port=in
#pragma HLS INTERFACE axis port=out
#pragma HLS INTERFACE s_axilite port=n_frames
#pragma HLS INTERFACE s_axilite port=return
    for (int f = 0; f < n_frames; f++) {
#pragma HLS PIPELINE II=16
        int x[16];
        ap_int<PDCT_W> y[16];
        for (int i = 0; i < 16; i++) x[i] = (int)in.read();
        pdct::dct16_frame<PDCT_W, PDCT_MODE>(x, y);
        for (int i = 0; i < 16; i++) out.write(y[i]);
    }
}
