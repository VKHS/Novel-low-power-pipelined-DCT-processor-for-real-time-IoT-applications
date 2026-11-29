function q = pdct_rno(z, s)
%PDCT_RNO  Round-half-to-odd arithmetic right shift by s bits (element-wise).
%   For s = 1 this is von Neumann rounding of the safe-scaling units: the
%   discarded bit is OR-ed into the LSB -- no adder, unbiased, no overflow.
if s == 0
    q = z;
    return;
end
q = floor(z / 2^s);
r = z - q * 2^s;
h = 2^(s - 1);
q = q + double(r > h) + double(r == h & mod(q, 2) == 0);
end
