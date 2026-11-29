function C = pdct_ref(n)
%PDCT_REF  Orthonormal n-point DCT-II matrix (X = C * x).
if nargin < 1, n = 8; end
[k, m] = ndgrid(0:n-1, 0:n-1);
C = sqrt(2 / n) * cos((2 * m + 1) .* k * pi / (2 * n));
C(1, :) = C(1, :) / sqrt(2);
end
