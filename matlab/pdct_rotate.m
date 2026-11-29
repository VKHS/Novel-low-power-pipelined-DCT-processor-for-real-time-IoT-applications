function [xr, xi] = pdct_rotate(p, q, r, G, E)
%PDCT_ROTATE  One micro-rotation of the unified rotation unit (Figs. 5 and 6):
%   radius scale-up (RSU, G guard bits) -> rotation by the Gaussian integer
%   a + jb -> radius scale-down (RSD, output signs included) -> one
%   round-half-to-even back to the word length.
P = pdct_terms(p, r.rsu, G);
Q = pdct_terms(q, r.rsu, G);
R = r.a * P - r.b * Q;
I = r.b * P + r.a * Q;
xr = pdct_rne(pdct_terms(R, r.rsd_re, E), G + E);
xi = pdct_rne(pdct_terms(I, r.rsd_im, E), G + E);
end
