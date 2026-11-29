function run_tests()
%RUN_TESTS  Self-checking test of the MATLAB/Octave model.
%   1. bit-exact against every vector set in ../vectors (the vectors of the RTL
%      and HLS test benches): 8-point, 16-point and 8 x 8 2-D processors
%   2. accuracy of both constant sets against the double-precision DCT
%   3. full-scale DC and range
%   Ends with error() if anything fails (non-zero exit status in batch mode):
%       octave --no-gui --eval "addpath('matlab'); run_tests"
%       matlab -batch "addpath('matlab'); run_tests"
here = fileparts(mfilename('fullpath'));
vec = fullfile(here, '..', 'vectors');
man = jsondecode(fileread(fullfile(vec, 'manifest.json')));
names = fieldnames(man);
nfail = 0;

% ------------------------------------------------------------- 1. golden vectors
for i = 1:numel(names)
    nm = names{i};
    e = man.(nm);
    X = load(fullfile(vec, [nm '_in.txt']));
    Yexp = load(fullfile(vec, [nm '_out.txt']));
    switch e.kind
        case 'dct8'
            Y = pdct8_fixed(X, e.w, e.mode);
        case 'dct16'
            Y = pdct16_fixed(X, e.w, e.mode);
        otherwise
            Y = pdct2d_fixed(X, e.w, e.mode);
    end
    nfail = nfail + report(sprintf('%-14s bit-exact (%d words)', nm, numel(Yexp)), isequal(Y, Yexp));
end

% ------------------------------------------------------------- 2. accuracy
rand('seed', 2023);
x = floor(rand(4000, 8) * 256) - 128;
x16 = floor(rand(2000, 16) * 256) - 128;
R8 = x * pdct_ref(8).';
R16 = x16 * pdct_ref(16).';
cases = {8,  'paper', 16, 35; 8,  'fine', 16, 80; 8,  'paper', 10, 34; 8,  'fine', 12, 60; ...
         16, 'paper', 16, 30; 16, 'fine', 16, 75};
for i = 1:size(cases, 1)
    n = cases{i, 1}; mode = cases{i, 2}; w = cases{i, 3};
    if n == 8
        Y = pdct8_fixed(x, w, mode) * sqrt(2) / 2^(w - 9);
        ref = R8;
    else
        Y = pdct16_fixed(x16, w, mode) * 2 / 2^(w - 9);
        ref = R16;
    end
    sqnr = 10 * log10(sum(ref(:).^2) / sum((Y(:) - ref(:)).^2));
    nfail = nfail + report(sprintf('%2d-point %-5s W=%2d: SQNR %.2f dB > %d dB', n, mode, w, sqnr, cases{i, 4}), ...
                           sqnr > cases{i, 4});
end

% ------------------------------------------------------------- 3. full scale
for w = [8 12 16]
    y = pdct8_fixed(-128 * ones(1, 8), w, 'paper');
    nfail = nfail + report(sprintf('W=%2d: full-scale negative DC = -2^(W-1), AC = 0', w), ...
                           isequal(y, [-2^(w - 1) 0 0 0 0 0 0 0]));
end

if nfail > 0
    error('run_tests:fail', '%d test(s) failed', nfail);
end
fprintf('ALL PASS\n');
end

function f = report(msg, ok)
if ok
    fprintf('PASS  %s\n', msg);
    f = 0;
else
    fprintf('FAIL  %s\n', msg);
    f = 1;
end
end
