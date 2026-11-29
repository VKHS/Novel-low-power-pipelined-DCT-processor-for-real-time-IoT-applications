function y = pdct_ss2(z, c, extra)
%PDCT_SS2  z * sqrt(2)/2 * 2^-extra with the constant of the mode (0.1011_2 for
%   'paper'), exact product, rounded half to odd.
if nargin < 3
    extra = 0;
end
y = pdct_rno(pdct_terms(z, c.ss2, c.S2), c.S2 + extra);
end
