function v = pdct_align(x, a)
%PDCT_ALIGN  Input word -> internal word: left shift by a, or (a < 0) a
%   rounding right shift (von Neumann for one bit).
if a >= 0
    v = x * 2^a;
else
    v = pdct_rno(x, -a);
end
end
