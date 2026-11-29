function y = pdct_terms(z, T, scale)
%PDCT_TERMS  Exact shift-add product z * sum(T(:,2) .* 2.^-T(:,1)) * 2^scale.
%   T is a [shift sign] term list (pdct_consts); every shift must be <= scale.
y = zeros(size(z));
for i = 1:size(T, 1)
    y = y + T(i, 2) * z * 2^(scale - T(i, 1));
end
end
