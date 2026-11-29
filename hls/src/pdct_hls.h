// ============================================================================
// pdct_hls.h -- Vitis HLS model of the pipelined low-power DCT processor
// ----------------------------------------------------------------------------
// Synthesizable kernels (top functions in pdct_top.cpp):
//
//   pdct8_top    the 8-point pipeline register for register (stage controllers,
//                delay lines, safe-scaling units, shared rotation unit): one
//                loop iteration = one clock, II = 1, bit- and cycle-exact with
//                rtl/pdct8_core.v.
//   pdct2d_top   the 8 x 8 2-D processor: row pipeline -> 64-word transpose
//                memory -> column pipeline, cycle-exact with rtl/pdct8_2d.v.
//   pdct16_top   the 16-point processor, one frame per call of the stage
//                functions (bit-exact with python/pdct/core16.py).
//
// Arithmetic: W-bit registers are ap_int<W>; the products inside the rotation
// units are exact 64-bit integers (pdct_consts.h, generated from the Python
// constants), rounded once to W bits.
// ============================================================================
#ifndef PDCT_HLS_H
#define PDCT_HLS_H

#include <cstdint>
#include "ap_int.h"
#include "hls_stream.h"
#include "pdct_consts.h"

#ifndef PDCT_W
#define PDCT_W 12          // word length W
#endif
#ifndef PDCT_MODE
#define PDCT_MODE 0        // 0: constants of the paper, 1: fine constants
#endif

namespace pdct {

static const int LATENCY = 19;      // 8-point pipeline, enabled clocks
static const int LATENCY_2D = 103;  // 8 x 8 2-D processor

// ------------------------------------------------------------------ rounding
inline int64_t vn1(int64_t z) {                 // /2, discarded bit OR-ed into the LSB
#pragma HLS INLINE
    return (z >> 1) | (z & 1);
}
inline int64_t rho(int64_t z, int s) {          // round half to odd
#pragma HLS INLINE
    int64_t q = z >> s, r = z - (q << s), half = (int64_t)1 << (s - 1);
    return (r > half) ? q + 1 : ((r == half) ? (q | 1) : q);
}
inline int64_t rne(int64_t z, int s) {          // round half to even
#pragma HLS INLINE
    int64_t q = z >> s, r = z - (q << s), half = (int64_t)1 << (s - 1);
    return (r > half || (r == half && (q & 1))) ? q + 1 : q;
}

// ------------------------------------------------------------------ constants by mode
template <int MODE> struct K;
template <> struct K<0> {
    static const int G = G_0, E = E_0, S2 = S2_0, G16 = G16_0, E16 = E16_0;
    static int64_t ss2_num(int64_t v) { return ss2_num_0(v); }
    static void rsu(int k, int64_t p, int64_t q, int64_t &P, int64_t &Q) { rsu_0(k, p, q, P, Q); }
    static void rot(int k, int64_t P, int64_t Q, int64_t &R, int64_t &I) { rot_0(k, P, Q, R, I); }
    static void rsd(int k, int64_t R, int64_t I, int64_t &a, int64_t &b) { rsd_0(k, R, I, a, b); }
    static void rot16(int k, int64_t p, int64_t q, int64_t &a, int64_t &b) { rot16_0(k, p, q, a, b); }
};
template <> struct K<1> {
    static const int G = G_1, E = E_1, S2 = S2_1, G16 = G16_1, E16 = E16_1;
    static int64_t ss2_num(int64_t v) { return ss2_num_1(v); }
    static void rsu(int k, int64_t p, int64_t q, int64_t &P, int64_t &Q) { rsu_1(k, p, q, P, Q); }
    static void rot(int k, int64_t P, int64_t Q, int64_t &R, int64_t &I) { rot_1(k, P, Q, R, I); }
    static void rsd(int k, int64_t R, int64_t I, int64_t &a, int64_t &b) { rsd_1(k, R, I, a, b); }
    static void rot16(int k, int64_t p, int64_t q, int64_t &a, int64_t &b) { rot16_1(k, p, q, a, b); }
};

template <int MODE>
inline int64_t ss2(int64_t v) {                 // v * sqrt(2)/2 (stage 3, two paths)
#pragma HLS INLINE
    return rho(K<MODE>::ss2_num(v), K<MODE>::S2);
}

// input word -> internal word: left shift by A, or (A = -1) /2 with von Neumann rounding
inline int64_t align(int64_t x, int a) {
#pragma HLS INLINE
    return (a >= 0) ? (x << a) : vn1(x);
}

// ============================================================================
// The 8-point pipeline (rtl/pdct8_core.v, python/pdct/pipeline8.py)
// ============================================================================
template <int W, int MODE>
struct Pipe8 {
    typedef ap_int<W> word;
    word l7[7], r1, r2, o1;                 // stage 1
    word f4[4], o2;                         // stage 2
    word l2[2], q1, q2, o3;                 // stage 3
    word dl[9], re[2], im[6], out;          // stage 4
    int64_t pa_re, pa_im, pb_re, pb_im;     // rotation unit (exact)
    word pc_re, pc_im;
    int ka, kb;
    ap_uint<3> ph1, ph2, ph3, ph4;          // stage controllers
    int fill;

    void reset() {
        for (int i = 0; i < 7; i++) l7[i] = 0;
        for (int i = 0; i < 4; i++) f4[i] = 0;
        for (int i = 0; i < 9; i++) dl[i] = 0;
        for (int i = 0; i < 6; i++) im[i] = 0;
        r1 = r2 = o1 = o2 = q1 = q2 = o3 = out = pc_re = pc_im = 0;
        l2[0] = l2[1] = re[0] = re[1] = 0;
        pa_re = pa_im = pb_re = pb_im = 0;
        ka = kb = 1;
        ph1 = 0; ph2 = 5; ph3 = 0; ph4 = 5;
        fill = 0;
    }

    // One enabled clock: x is the aligned input word.  Returns the output port
    // of this clock (the OUT register) and its valid flag.
    word step(word x, bool &valid) {
#pragma HLS INLINE
        valid = (fill >= LATENCY);
        const word port = out;
        // ---- stage 1
        const int n = ph1;
        const word a = (n == 7) ? l7[6] : r1;
        const word sm = a + x, df = a - x;
        const word o1n = (n == 0) ? r2 : ((n == 2 || n == 4 || n == 6) ? sm : r1);
        const word r1n = (n == 0) ? r1 : ((n == 1 || n == 3 || n == 5) ? x : df);
        const word r2n = (n == 7) ? sm : r2;
        // ---- stage 2 (safe scaling /2)
        const int m = ph2;
        const word ys = vn1(o1);
        const word a2 = f4[3];
        const bool thru = (m < 4) || (m == 7);
        const word f4n = thru ? ys : word(a2 - ys);
        const word o2n = thru ? a2 : word(a2 + ys);
        // ---- stage 3 (safe scaling /2, sqrt(2)/2 on two paths)
        const int k = ph3;
        const word zs = (k == 3 || k == 7) ? word(ss2<MODE>(o2)) : word(vn1(o2));
        const word a3 = (k == 7) ? q1 : l2[1];
        const word sm3 = a3 + zs, df3 = zs - a3;
        word o3n;
        if (k == 0) o3n = q2;
        else if (k == 1 || k == 4) o3n = q1;
        else if (k == 5 || k == 6) o3n = zs;
        else o3n = sm3;
        const word q1n = (k == 2 || k == 7) ? df3 : ((k == 4) ? zs : q1);
        const word q2n = (k == 3) ? df3 : q2;
        // ---- stage 4 (shared rotation unit, delay lines)
        const int j = ph4;
        const word w = o3;
        int64_t pa_re_n = pa_re, pa_im_n = pa_im;
        int ka_n = ka;
        if (j == 4 || j == 5 || j == 7) {
            ka_n = (j == 5) ? 1 : ((j == 4) ? 2 : 3);
            const word imv = (j == 5) ? dl[3] : dl[0];
            K<MODE>::rsu(ka_n, (int64_t)w, (int64_t)imv, pa_re_n, pa_im_n);
        }
        int64_t pb_re_n, pb_im_n, y_re, y_im;
        K<MODE>::rot(ka, pa_re, pa_im, pb_re_n, pb_im_n);
        K<MODE>::rsd(kb, pb_re, pb_im, y_re, y_im);
        const word pc_re_n = rne(y_re, K<MODE>::G + K<MODE>::E);
        const word pc_im_n = rne(y_im, K<MODE>::G + K<MODE>::E);
        word outn;
        switch (j) {
            case 0: case 2: outn = pc_re; break;
            case 1: outn = re[1]; break;
            case 3: outn = dl[8]; break;
            case 4: outn = pc_im; break;
            case 7: outn = dl[6]; break;
            default: outn = im[5]; break;
        }
        // ---- clock edge
        for (int i = 6; i > 0; i--) l7[i] = l7[i - 1];
        l7[0] = x; r1 = r1n; r2 = r2n; o1 = o1n;
        for (int i = 3; i > 0; i--) f4[i] = f4[i - 1];
        f4[0] = f4n; o2 = o2n;
        l2[1] = l2[0]; l2[0] = zs; q1 = q1n; q2 = q2n; o3 = o3n;
        for (int i = 8; i > 0; i--) dl[i] = dl[i - 1];
        dl[0] = w;
        re[1] = re[0]; re[0] = pc_re;
        for (int i = 5; i > 0; i--) im[i] = im[i - 1];
        im[0] = pc_im;
        pa_re = pa_re_n; pa_im = pa_im_n; kb = ka; ka = ka_n;
        pb_re = pb_re_n; pb_im = pb_im_n;
        pc_re = pc_re_n; pc_im = pc_im_n;
        out = outn;
        ph1++; ph2++; ph3++; ph4++;
        if (fill < LATENCY) fill++;
        return port;
    }
};

// ============================================================================
// The 8 x 8 2-D processor (rtl/pdct8_2d.v, python/pdct/pipeline2d.py)
// ============================================================================
template <int W, int MODE>
struct Pipe2D {
    Pipe8<W, MODE> row, col;
    ap_int<W> mem[64], mr;
    ap_uint<6> i;
    bool p, started;

    void reset() {
        row.reset(); col.reset();
        for (int a = 0; a < 64; a++) mem[a] = 0;
        mr = 0; i = 0; p = false; started = false;
    }

    // one enabled clock; x: 8-bit sample
    ap_int<W> step(int x, bool &valid) {
#pragma HLS INLINE
        valid = started && (col.fill >= LATENCY);
        const ap_int<W> port = col.out;
        bool rv;
        const ap_int<W> ry = row.step(ap_int<W>(align(x, W - 9)), rv);
        if (started) {
            bool cv;
            col.step(ap_int<W>(vn1(mr)), cv);
        }
        if (rv) {
            const int ii = i;
            const int addr = p ? (((ii & 7) << 3) | (ii >> 3)) : ii;
            const bool start = p && (ii == 0);
            mr = mem[addr];
            mem[addr] = ry;
            i++;
            if (ii == 63) p = !p;
            if (start) started = true;
        }
        return port;
    }
};

// ============================================================================
// The 16-point processor (python/pdct/core16.py): one frame
// ============================================================================
template <int W, int MODE>
void dct8_graph(const int64_t v[8], int64_t X[8]) {
    // stage 1 (pairs of the in-order stream)
    const int64_t p0 = v[0] + v[7], p1 = v[1] + v[2], p2 = v[1] - v[2], p3 = v[3] + v[4];
    const int64_t p4 = v[3] - v[4], p5 = v[5] + v[6], p6 = v[5] - v[6], p7 = v[0] - v[7];
    // stage 2
    const int64_t q0 = vn1(p0), q1 = vn1(p1), q2 = vn1(p2), q3 = vn1(p3);
    const int64_t q4 = vn1(p4), q5 = vn1(p5), q6 = vn1(p6), q7 = vn1(p7);
    const int64_t s0 = q3 + q0, s1 = q1 + q5, s2 = q2 + q6, s3 = q3 - q0;
    const int64_t s4 = q4, s5 = q1 - q5, s6 = q2 - q6, s7 = q7;
    // stage 3
    const int64_t r0 = vn1(s0), r1 = vn1(s1), r2 = vn1(s2), r3 = vn1(s3);
    const int64_t r4 = ss2<MODE>(s4), r5 = vn1(s5), r6 = vn1(s6), r7 = ss2<MODE>(s7);
    const int64_t t[8] = {r1 + r0, r0 - r1, r2 + r4, r3, r4 - r2, r5 + r7, r6, r7 - r5};
    // stage 4
    X[0] = t[0];
    X[4] = t[1];
    static const int IN_RE[4] = {0, 5, 3, 7}, IN_IM[4] = {0, 2, 6, 4};
    static const int OUT_RE[4] = {0, 1, 2, 3}, OUT_IM[4] = {0, 7, 6, 5};
    for (int k = 1; k <= 3; k++) {
        int64_t P, Q, R, I, a, b;
        K<MODE>::rsu(k, t[IN_RE[k]], t[IN_IM[k]], P, Q);
        K<MODE>::rot(k, P, Q, R, I);
        K<MODE>::rsd(k, R, I, a, b);
        X[OUT_RE[k]] = rne(a, K<MODE>::G + K<MODE>::E);
        X[OUT_IM[k]] = rne(b, K<MODE>::G + K<MODE>::E);
    }
}

template <int W, int MODE>
void dct16_frame(const int x[16], ap_int<W> y[16]) {
    int64_t v[16], s[8], d[8], se[8], xe[8];
    for (int i = 0; i < 16; i++) v[i] = align(x[i], W - 9);
    for (int n = 0; n < 8; n++) {
        s[n] = v[n] + v[15 - n];                       // stage 1
        d[n] = v[n] - v[15 - n];
    }
    for (int n = 0; n < 8; n++) se[n] = vn1(s[n]);     // even part: stages 2-5
    dct8_graph<W, MODE>(se, xe);
    int64_t e[8];
    for (int n = 0; n < 8; n++) e[n] = vn1(d[n]);      // odd part, stage 2
    const int64_t c34p = e[3] + e[4], c34m = e[4] - e[3], c16p = e[1] + e[6], c16m = e[6] - e[1];
    const int S2 = K<MODE>::S2;                        // stage 3
    const int64_t h34p = rho(K<MODE>::ss2_num(c34p), S2 + 1), h34m = rho(K<MODE>::ss2_num(c34m), S2 + 1);
    const int64_t h16p = rho(K<MODE>::ss2_num(c16p), S2 + 1), h16m = rho(K<MODE>::ss2_num(c16m), S2 + 1);
    const int64_t g0 = vn1(e[0]), g7 = vn1(e[7]), g2 = vn1(e[2]), g5 = vn1(e[5]);
    const int64_t ap_re = g0 + h34p, am_re = g0 - h34p, ap_im = h34m - g7, am_imc = h34m + g7;
    const int64_t bp_re = g2 + h16p, bm_re = g2 - h16p, bp_im = h16m - g5, bm_imc = h16m + g5;
    const int S = K<MODE>::G16 + K<MODE>::E16;         // stage 4: rotation unit A
    int64_t a, b, pr, pi, qr, qi, pr2, pi2, qr2, qi2;
    K<MODE>::rot16(1, ap_re, ap_im, a, b);   pr = rne(a, S);  pi = rne(b, S);
    K<MODE>::rot16(2, bp_re, bp_im, a, b);   qr = rne(a, S);  qi = rne(b, S);
    K<MODE>::rot16(3, am_re, am_imc, a, b);  pr2 = rne(a, S); pi2 = rne(b, S);
    K<MODE>::rot16(4, bm_re, bm_imc, a, b);  qr2 = rne(a, S); qi2 = rne(b, S);
    const int64_t dr = pr - qr, di = pi - qi, dr2 = pr2 - qr2, di2 = pi2 - qi2;   // stage 5
    for (int i = 0; i < 8; i++) y[2 * i] = xe[i];
    y[1] = pr + qr;                 y[15] = pi + qi;
    y[9] = ss2<MODE>(dr - di);      y[7] = ss2<MODE>(dr + di);
    y[13] = pr2 + qr2;              y[3] = pi2 + qi2;
    y[5] = ss2<MODE>(dr2 + di2);    y[11] = ss2<MODE>(di2 - dr2);
}

}  // namespace pdct

// ---------------------------------------------------------------- top functions
typedef ap_uint<9> in9_t;                        // {in_valid, in_data}
typedef ap_uint<PDCT_W + 4> out8_t;              // {out_valid, out_index, out_data}
typedef ap_uint<PDCT_W + 7> out2d_t;             // {out_valid, v, u, out_data}

void pdct8_top(hls::stream<in9_t> &in, hls::stream<out8_t> &out, int n_clocks, bool reset);
void pdct2d_top(hls::stream<in9_t> &in, hls::stream<out2d_t> &out, int n_clocks, bool reset);
void pdct16_top(hls::stream<ap_int<8> > &in, hls::stream<ap_int<PDCT_W> > &out, int n_frames);

#endif
