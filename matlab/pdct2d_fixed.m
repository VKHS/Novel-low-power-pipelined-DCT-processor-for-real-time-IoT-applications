function Y = pdct2d_fixed(X, w, mode)
%PDCT2D_FIXED  Bit-accurate model of the 8 x 8 2-D processor (rtl/pdct8_2d.v).
%   X: N-by-64, one block per row in raster order (8-bit samples).
%   Y: N-by-64, the coefficients of each block in column order (index v*8 + u),
%      the orthonormal 2-D DCT divided by 2 with W - 10 fraction bits.
%   Row pass: pdct8_fixed with 8-bit inputs; column pass: pdct8_fixed with
%   nine integer and W - 9 fraction bits (one rounding step on entry).
if nargin < 3, mode = 'paper'; end
X = double(X);
N = size(X, 1);
R = reshape(X.', 8, 8 * N).';                          % rows of all blocks
Yr = pdct8_fixed(R, w, mode, 8, 0);                    % (n, r) x v
Yr3 = reshape(Yr.', 8, 8, N);                          % (v, r, n)
C = reshape(permute(Yr3, [2 1 3]), 8, 8 * N).';        % columns: (n, v) x r
Yc = pdct8_fixed(C, w, mode, 9, w - 9);                % (n, v) x u
Y = reshape(Yc.', 64, N).';
end
