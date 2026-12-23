// The 8-point processor as a plain integer function, written from the flow graph of the paper
// (Fig. 3), the micro-rotations of Fig. 6 and the rounding rules of docs/implementation.md.  It
// shares no code, no table and no generated file with the RTL or with the Python model.
#ifndef PDCT_REFERENCE_H
#define PDCT_REFERENCE_H
#include <cstdint>
namespace ref {
typedef long long ll;

inline ll half_even(ll z, int s) {                 // round half to even
    ll q = z >> s, r = z - (q << s), h = 1LL << (s - 1);
    return q + ((r > h) || (r == h && (q & 1)));
}
inline ll half_odd(ll z, int s) {                  // round half to odd (s = 1: von Neumann)
    ll q = z >> s, r = z - (q << s), h = 1LL << (s - 1);
    return r > h ? q + 1 : (r == h ? (q | 1) : q);
}
struct Rot { ll u, a, b, dre, dim; };
inline void rotate(int mode, int k, ll p, ll q, ll &re, ll &im) {
    static const Rot T[2][4] = {
        {{0, 0, 0, 0, 0}, {20, 10, -2, 1280, -1280}, {27, 50, 21, -253, -253}, {15, 50, 33, 292, 292}},
        {{0, 0, 0, 0, 0}, {4, 191, -38, 21538, -21538}, {2, 268, 111, -40897, -40897}, {1, 431, 288, 32366, 32366}}};
    const Rot &r = T[mode][k];
    const int S = mode ? 24 : 18;
    const ll P = r.u * p, Q = r.u * q;
    re = half_even(r.dre * (r.a * P - r.b * Q), S);
    im = half_even(r.dim * (r.b * P + r.a * Q), S);
}
// x: input words with f_in fraction bits; W-bit words with W - b_in - 1 fraction bits inside
inline void dct8(const ll *x, ll *X, int W, int mode, int b_in = 8, int f_in = 0) {
    const int align = (W - b_in - 1) - f_in;
    ll v[8], p[8], s[8], t[8];
    for (int i = 0; i < 8; i++) v[i] = align >= 0 ? x[i] * (1LL << align) : half_odd(x[i], -align);
    // stage 1
    p[0] = v[0] + v[7]; p[7] = v[0] - v[7];
    p[1] = v[1] + v[2]; p[2] = v[1] - v[2];
    p[3] = v[3] + v[4]; p[4] = v[3] - v[4];
    p[5] = v[5] + v[6]; p[6] = v[5] - v[6];
    for (int i = 0; i < 8; i++) p[i] = half_odd(p[i], 1);
    // stage 2
    s[0] = p[3] + p[0]; s[3] = p[3] - p[0];
    s[1] = p[1] + p[5]; s[5] = p[1] - p[5];
    s[2] = p[2] + p[6]; s[6] = p[2] - p[6];
    s[4] = p[4]; s[7] = p[7];
    for (int i = 0; i < 8; i++) {
        if (i == 4 || i == 7) s[i] = mode ? half_odd(11585 * s[i], 14) : half_odd(11 * s[i], 4);
        else s[i] = half_odd(s[i], 1);
    }
    // stage 3
    t[0] = s[1] + s[0]; t[1] = s[0] - s[1];
    t[2] = s[2] + s[4]; t[4] = s[4] - s[2];
    t[3] = s[3]; t[6] = s[6];
    t[5] = s[5] + s[7]; t[7] = s[7] - s[5];
    // stage 4
    X[0] = t[0]; X[4] = t[1];
    rotate(mode, 1, t[5], t[2], X[1], X[7]);
    rotate(mode, 2, t[3], t[6], X[2], X[6]);
    rotate(mode, 3, t[7], t[4], X[3], X[5]);
}
// 8 x 8 block in raster order -> coefficients in the output order of the 2-D processor
// (v outer, u inner); the column pass takes the row words as 9.(W - 9) numbers
inline void dct8x8(const ll *x, ll *X, int W, int mode) {
    ll r[64], c[8], y[8];
    for (int i = 0; i < 8; i++) dct8(x + 8 * i, r + 8 * i, W, mode);
    for (int v = 0; v < 8; v++) {
        for (int i = 0; i < 8; i++) c[i] = r[8 * i + v];
        dct8(c, y, W, mode, 9, W - 9);
        for (int u = 0; u < 8; u++) X[8 * v + u] = y[u];
    }
}
}  // namespace ref
#endif
