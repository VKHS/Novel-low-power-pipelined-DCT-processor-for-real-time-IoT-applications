function Y = pdct8_graph(v, c)
%PDCT8_GRAPH  The modified Loeffler flow graph of the 8-point processor (Fig. 3)
%   on aligned words v (N-by-8); c = pdct_consts(mode).  Stages:
%     1  (x0,x7) (x1,x2) (x3,x4) (x5,x6) butterflies of the in-order stream
%     2  /2, then (x'1,x'5) (x'2,x'6) (x'3,x'0); x'4, x'7 pass
%     3  /2 (x''4, x''7: sqrt(2)/2), then (x''1,x''0) (x''2,x''4) (x''5,x''7)
%     4  COR.1 -pi/16, COR.2 pi/8 (gain sqrt2), COR.3 3pi/16; X0, X4 bypass
p0 = v(:,1) + v(:,8);  p1 = v(:,2) + v(:,3);  p2 = v(:,2) - v(:,3);  p3 = v(:,4) + v(:,5);
p4 = v(:,4) - v(:,5);  p5 = v(:,6) + v(:,7);  p6 = v(:,6) - v(:,7);  p7 = v(:,1) - v(:,8);
q0 = pdct_rno(p0, 1); q1 = pdct_rno(p1, 1); q2 = pdct_rno(p2, 1); q3 = pdct_rno(p3, 1);
q4 = pdct_rno(p4, 1); q5 = pdct_rno(p5, 1); q6 = pdct_rno(p6, 1); q7 = pdct_rno(p7, 1);
s0 = q3 + q0;  s1 = q1 + q5;  s2 = q2 + q6;  s3 = q3 - q0;
s4 = q4;       s5 = q1 - q5;  s6 = q2 - q6;  s7 = q7;
r0 = pdct_rno(s0, 1); r1 = pdct_rno(s1, 1); r2 = pdct_rno(s2, 1); r3 = pdct_rno(s3, 1);
r4 = pdct_ss2(s4, c); r5 = pdct_rno(s5, 1); r6 = pdct_rno(s6, 1); r7 = pdct_ss2(s7, c);
t0 = r1 + r0;  t1 = r0 - r1;  t2 = r2 + r4;  t3 = r3;
t4 = r4 - r2;  t5 = r5 + r7;  t6 = r6;       t7 = r7 - r5;
Y = zeros(size(v));
Y(:, 1) = t0;
Y(:, 5) = t1;
[Y(:, 2), Y(:, 8)] = pdct_rotate(t5, t2, c.rot(1), c.G, c.E);   % X1, X7
[Y(:, 3), Y(:, 7)] = pdct_rotate(t3, t6, c.rot(2), c.G, c.E);   % X2, X6
[Y(:, 4), Y(:, 6)] = pdct_rotate(t7, t4, c.rot(3), c.G, c.E);   % X3, X5
end
