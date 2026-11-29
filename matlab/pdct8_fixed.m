function Y = pdct8_fixed(X, w, mode, b_in, f_in)
%PDCT8_FIXED  Bit-accurate model of the pipelined 8-point DCT processor.
%   Y = PDCT8_FIXED(X, W, MODE) transforms every row of the N-by-8 integer
%   matrix X (8-bit samples) and returns the N-by-8 output words: the
%   orthonormal DCT divided by sqrt(2) with F = W - 9 fraction bits, exactly
%   as rtl/pdct8_core.v produces them.  MODE: 'paper' (constants of the paper)
%   or 'fine'.  B_IN, F_IN: integer and fraction bits of the inputs (8, 0).
if nargin < 3, mode = 'paper'; end
if nargin < 4, b_in = 8; end
if nargin < 5, f_in = 0; end
X = double(X);
if size(X, 2) ~= 8
    error('pdct8_fixed:size', 'X must have 8 columns');
end
c = pdct_consts(mode);
F = w - b_in - 1;
Y = pdct8_graph(pdct_align(X, F - f_in), c);
end
