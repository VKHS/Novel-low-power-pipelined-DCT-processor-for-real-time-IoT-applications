#!/usr/bin/env node
/* Self-check of the results page, without a browser:
 *
 *   node artifact/tests/selfcheck.js [artifact/index.html]
 *
 * - SHA-256 (the page's own implementation) against Node's crypto, and the digests of every
 *   vector file against artifact/data/evidence.json
 * - the page model (artifact/src/model.js) against all golden vector sets, clock by clock for the
 *   streamed sets, and deliberate faults that the vectors must catch
 * - the rotation constants of the page model against the build record
 * - the "clock by clock" player: its words against the Python trace, its register tags against the
 *   page's own pipeline model, at every clock
 * - freshness of evidence.json (source digest recomputed here), and, if present, that index.html
 *   embeds exactly these data and requests nothing from the network
 */
'use strict';
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const ROOT = path.resolve(__dirname, '..', '..');
const ART = path.join(ROOT, 'artifact');
const Sha256 = require(path.join(ART, 'src', 'sha256.js'));
const Model = require(path.join(ART, 'src', 'model.js'));
const Player = require(path.join(ART, 'src', 'player.js'));

let failures = 0, total = 0;
function check(name, fn) {
  total++;
  try {
    const detail = fn();
    console.log(`  ok    ${name}${detail ? '  (' + detail + ')' : ''}`);
  } catch (e) {
    failures++;
    console.log(`  FAIL  ${name}\n        ${String(e.message || e).split('\n').join('\n        ')}`);
  }
}
const eq = (a, b, msg) => { if (a !== b) throw new Error(`${msg || 'values differ'}: ${a} !== ${b}`); };
const ok = (c, msg) => { if (!c) throw new Error(msg || 'assertion failed'); };
const read = (...p) => fs.readFileSync(path.join(ROOT, ...p), 'utf8');
const sha = (b) => crypto.createHash('sha256').update(b).digest('hex');

const evidence = JSON.parse(fs.readFileSync(path.join(ART, 'data', 'evidence.json'), 'utf8'));
const manifest = JSON.parse(read('vectors', 'manifest.json'));
const SETS = Object.keys(manifest);
const SUFFIX = { in: 'in.txt', out: 'out.txt', stim: 'stim.hex', expect: 'expect.hex' };
const files = {};
for (const name of SETS) {
  files[name] = {};
  for (const [k, suf] of Object.entries(SUFFIX)) {
    const p = path.join(ROOT, 'vectors', `${name}_${suf}`);
    if (fs.existsSync(p)) files[name][k] = fs.readFileSync(p, 'utf8');
  }
}

console.log('SHA-256');
check('known answers (FIPS 180-4)', () => {
  eq(Sha256.hex(''), 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855');
  eq(Sha256.hex('abc'), 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
  eq(Sha256.hex('abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq'),
     '248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1');
});
check('against Node crypto on lengths 0..300 and 100 000 bytes', () => {
  let seed = 12345;
  const rnd = () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed & 255; };
  const sizes = Array.from({ length: 301 }, (_, i) => i).concat([100000]);
  for (const n of sizes) {
    const b = new Uint8Array(n).map(rnd);
    eq(Sha256.digest(b), sha(b), `length ${n}`);
  }
  return `${sizes.length} messages`;
});
check('digests of all vector files equal evidence.json (and Node crypto)', () => {
  let n = 0;
  for (const name of SETS) {
    for (const [k, text] of Object.entries(files[name])) {
      const d = Sha256.hex(text);
      eq(d, evidence.vectors.sets[name].files[SUFFIX[k]].sha256, `${name}_${SUFFIX[k]}`);
      eq(d, sha(text), `${name}_${SUFFIX[k]} (crypto)`);
      n++;
    }
  }
  eq(Sha256.hex(read('vectors', 'manifest.json')), evidence.vectors.manifest.sha256, 'manifest.json');
  return `${n + 1} files`;
});

console.log('Page model');
check('reproduces every vector set (streamed sets clock by clock, first output on its clock)', () => {
  let words = 0;
  for (const name of SETS) {
    const r = Model.replay(manifest[name], files[name]);
    ok(r.ok, `${name}: ${r.mismatches} mismatches, first output ${r.first} (expected ${r.expectedFirst})`);
    words += r.words;
  }
  return `${SETS.length} sets, ${words} words`;
});
const tab = (f) => { const t = JSON.parse(JSON.stringify(Model.TABLES)); f(t); return t; };
const FAULTS = [
  ['COR.2 Gaussian integer 50 + j20', { over: (c, m) => { if (m === 'paper') c.rot[2].b = 20; } }],
  ['x″4, x″7 scaled by 0.1010₂', { over: (c, m) => { if (m === 'paper') c.ss2 = [[1, 1], [3, 1]]; } }],
  ['fine COR.3 scale-down without its last term', { over: (c, m) => { if (m === 'fine') { c.rot[3].re.pop(); c.rot[3].im.pop(); } } }],
  ['16-point O3 imaginary part not negated', { over: (c) => { c.rot16[3].im = c.rot16[3].im.map(([s, g]) => [s, -g]); } }],
  ['safe scaling truncates', { round: { vn: (z) => Math.floor(z / 2) } }],
  ['stage 4 takes X7 from tap 9', { tables: tab((t) => { t.s4Out[7] = 'DL8'; }) }],
  ['stage 3 sends x‴7 before x‴4', { tables: tab((t) => { [t.s3Out[0], t.s3Out[1]] = [t.s3Out[1], t.s3Out[0]]; }) }],
  ['clock enable tied high', { ignoreEnable: true }],
];
check(`each of ${FAULTS.length} deliberate faults makes at least one set fail`, () => {
  const out = [];
  for (const [name, opts] of FAULTS) {
    const failing = SETS.filter((n) => { try { return !Model.replay(manifest[n], files[n], opts).ok; } catch (e) { return true; } });
    ok(failing.length > 0, `not noticed: ${name}`);
    out.push(`${name}: ${failing.length}`);
  }
  return out.join('; ');
});
check('a single flipped bit in an expected word is caught', () => {
  const name = SETS.find((n) => manifest[n].kind === 'dct8');
  const lines = files[name].expect.split('\n');
  const v = parseInt(lines[5], 16) ^ 1;
  lines[5] = v.toString(16).padStart(lines[5].trim().length, '0');
  ok(!Model.replay(manifest[name], { ...files[name], expect: lines.join('\n') }).ok, 'flipped bit not noticed');
});
check('rotation errors computed by the page model equal the build record', () => {
  let n = 0;
  for (const m of ['paper', 'fine']) {
    for (const r of Model.analyse(m)) {
      const e = evidence.constants[m].rotations.find((x) => x.k === r.k);
      ok(Math.abs(r.angleErr - e.angle_err_rad) <= 1e-9 + 2e-6 * Math.abs(e.angle_err_rad), `${m} COR.${r.k} angle`);
      ok(Math.abs(r.gainErr - e.gain_err) <= 1e-9 + 2e-6 * Math.abs(e.gain_err), `${m} COR.${r.k} gain`);
      n++;
    }
  }
  return `${n} rotations`;
});

console.log('Build record');
function sourceDigest() {
  const list = [];
  for (const f of fs.readdirSync(path.join(ROOT, 'python', 'pdct')).filter((f) => f.endsWith('.py')).sort()) list.push(`python/pdct/${f}`);
  for (const f of fs.readdirSync(path.join(ROOT, 'vectors')).sort()) {
    if (fs.statSync(path.join(ROOT, 'vectors', f)).isFile()) list.push(`vectors/${f}`);
  }
  const h = crypto.createHash('sha256');
  for (const rel of list) h.update(`${rel}:${sha(fs.readFileSync(path.join(ROOT, rel)))}\n`);
  return { sha256: h.digest('hex'), n: list.length };
}
check('evidence.json was generated from the current sources and vectors', () => {
  const s = sourceDigest();
  eq(s.n, evidence.meta.source.n_files, 'number of files');
  eq(s.sha256, evidence.meta.source.sha256, 'source digest (run: python3 scripts/make_artifact.py)');
  return `digest ${s.sha256.slice(0, 12)}, ${s.n} files`;
});
check('every cross-check and every control of the Python run passed', () => {
  const bad = evidence.cross_checks.filter((c) => !c.ok).map((c) => c.id)
    .concat(evidence.controls.filter((c) => !c.detected).map((c) => c.fault));
  ok(bad.length === 0, bad.join(', '));
  return `${evidence.cross_checks.length} checks, ${evidence.controls.length} controls`;
});
check('every claim has a basis, evidence and a command', () => {
  const kinds = new Set(['built', 'ci', 'tool', 'paper', 'pending']);
  for (const c of evidence.claims) {
    ok(kinds.has(c.basis), `${c.id}: basis ${c.basis}`);
    ok(c.claim && c.evidence && c.reproduce, `${c.id}: incomplete`);
  }
  return `${evidence.claims.length} claims`;
});

const pagePath = process.argv[2] || path.join(ART, 'index.html');
if (fs.existsSync(pagePath)) {
  console.log('Page');
  const html = fs.readFileSync(pagePath, 'utf8');
  const blob = (id) => {
    const m = html.match(new RegExp(`<script type="application/json" id="${id}">([\\s\\S]*?)</script>`));
    if (!m) throw new Error(`no <script id="${id}">`);
    return JSON.parse(m[1]);
  };
  check('embedded evidence equals artifact/data/evidence.json', () => {
    eq(JSON.stringify(blob('evidence')), JSON.stringify(evidence));
  });
  check('embedded vector files equal vectors/', () => {
    const v = blob('vectors');
    eq(v['manifest.json'], read('vectors', 'manifest.json'));
    for (const name of SETS) for (const k of Object.keys(files[name])) eq(v.sets[name][k], files[name][k], `${name}.${k}`);
  });
  const flow = blob('flow');
  check('player: the forty words of three frames equal the Python trace', () => {
    const g = flow.golden, c = Model.constants(g.mode);
    eq(flow.words.length, 40, 'words of a frame');
    g.frames.forEach((f, k) => Player.values(flow, f, g.w, c).forEach((v, i) => eq(v, g.raw[k][i], `frame ${k}, ${Player.nameOf(flow.words[i])}`)));
    return `${40 * g.frames.length} words`;
  });
  check('player: at every clock every tagged register of the pipeline model holds its word', () => {
    let seed = 7, n = 0;
    const rnd = () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return (seed >> 16 & 255) - 128; };
    const tags = Player.tags(flow);
    /* F4 and L2 (and Q1 once per frame) take a word behind the scaling in front of the adder: half, or sqrt(2)/2 for x''4 and x''7 */
    const held = (r, d, v, c) => (r.startsWith('F4') && d.stage === 1 ? Model.vn(v)
      : /^(L2|Q1)/.test(r) && d.stage === 2 ? (d.index === 4 || d.index === 7 ? Model.rho(Model.terms(v, c.ss2, c.S2), c.S2) : Model.vn(v)) : v);
    for (const mode of ['paper', 'fine']) {
      for (const w of [8, 12, 16]) {
        const c = Model.constants(mode), frames = Array.from({ length: Player.NF }, () => Array.from({ length: 8 }, rnd));
        const V = frames.map((f) => Player.values(flow, f, w, c)), C = Player.contents(flow, frames, w, c);
        tags.forEach((at, t) => {
          for (const [r, [i, f]] of Object.entries(at)) {
            if (/^P[AB]/.test(r)) continue;                 // scaled words inside the rotation unit
            eq(C[t][r], held(r, flow.words[i], V[f][i], c), `W = ${w}, ${mode}, clock ${t}, ${r} (${Player.nameOf(flow.words[i])} of frame ${f})`);
            n++;
          }
        });
      }
    }
    return `${n} register contents`;
  });
  check('player: every word is made once, waits at its register and leaves; one sample in and one coefficient out per clock', () => {
    const LAST = Player.clocks(flow);
    let made = 0, input = 0, output = 0;
    for (let t = 0; t <= LAST; t++) {
      const a = Player.actions(flow, t);
      input += a.input.length; output += a.output.length; made += a[1].concat(a[2], a[3]).reduce((s, e) => s + e[2].length, 0);
      ok(a.input.length <= 1 && a.output.length <= 1 && [1, 2, 3, 4].every((s) => a[s].length <= 1), `two actions of one unit in clock ${t}`);
    }
    eq(input, 8 * Player.NF, 'samples'); eq(output, 8 * Player.NF, 'coefficients'); eq(made, 24 * Player.NF, 'words after stages 1 to 3');
    for (const d of flow.words.filter((q) => q.stage < 4)) {
      const y = flow.row0 + flow.pitch * d.index;
      for (let u = d.born; u <= d.used; u++) { const p = Player.place(flow, d, u); ok(Math.abs(p[0] - d.at[u - d.born]) < 1e-6 && Math.abs(p[1] - y) < 1e-6, `${Player.nameOf(d)} at clock ${u}`); }
    }
    return `${made} words made`;
  });
  check('the page requests nothing from the network', () => {
    const code = html.replace(/<script type="application\/json"[\s\S]*?<\/script>/g, '');
    const bad = [];
    for (const re of [/<script[^>]*\ssrc=/i, /<link[^>]*\shref=/i, /<img[^>]*\ssrc=["']?https?:/i, /<iframe/i,
                      /@import/i, /url\(\s*["']?(https?:)?\/\//i, /\bfetch\s*\(/, /XMLHttpRequest/, /WebSocket/,
                      /navigator\.sendBeacon/, /\bimport\s*\(/]) {
      if (re.test(code)) bad.push(String(re));
    }
    ok(bad.length === 0, bad.join(', '));
    return `${(html.length / 1024).toFixed(0)} KiB`;
  });
}

console.log(`\n${total - failures}/${total} checks passed`);
process.exit(failures ? 1 : 0);
