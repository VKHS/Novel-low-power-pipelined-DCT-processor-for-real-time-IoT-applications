/* The pipeline at work: every word of three frames at every clock, with samples of your own.
   Places and schedule come from the trace of the cycle-accurate Python model (scripts/figs/flow8.py, page_data).
   Values and register contents are computed here, by model.js.  The first part needs no document;
   artifact/tests/selfcheck.js compares the tags with the registers of the page's own pipeline model. */
const Player = ((Model) => {
  'use strict';
  const NF = 3;                                           // frames in the picture
  const PRIME = ['', '′', '″', '‴'];
  const nameOf = (d) => (d.stage === 4 ? `X${d.index}` : `x${PRIME[d.stage]}${d.index}`);
  const line = (r, n) => Array.from({ length: n }, (_, i) => `${r}.${i}`);
  const BANKS = [
    ['Stage 1', [...line('L7', 7), 'R1', 'R2', 'O1']],
    ['Stage 2', [...line('F4', 4), 'O2']],
    ['Stage 3', [...line('L2', 2), 'Q1', 'Q2', 'O3']],
    ['Stage 4, waiting words', line('DL', 9)],
    ['Rotation unit', ['PA.re', 'PA.im', 'PB.re', 'PB.im', 'PC.re', 'PC.im']],
    ['Output order', [...line('RE', 2), ...line('IM', 6), 'OUT']],
  ];
  const REGS = BANKS.flatMap((b) => b[1]);
  const clocks = (D) => D.latency + 8 * NF;               // clock after the last coefficient

  /* the forty words of a frame, in the order of D.words */
  function values(D, frame, w, c) {
    const n = Model.nodes8(frame.map((x) => Model.align(x, w - 9)), c);
    return D.words.map((d) => n[d.stage][d.index]);
  }
  /* per clock: register -> [number of the word, frame] */
  function tags(D) {
    const out = Array.from({ length: clocks(D) + 1 }, () => ({}));
    for (let f = 0; f < NF; f++) {
      D.words.forEach((d, i) => {
        for (const [t, regs] of Object.entries(d.where)) for (const r of regs) if (out[+t + 8 * f]) out[+t + 8 * f][r] = [i, f];
      });
    }
    return out;
  }
  /* per clock: register -> content, from the page's own cycle-accurate model */
  function contents(D, frames, w, c) {
    const p = new Model.Pipe8(w, c, w - 9), x = frames.flat(), out = [];
    for (let t = 0; t <= clocks(D); t++) {
      out.push(Object.fromEntries(REGS.map((r) => {
        const [a, b] = r.split('.');
        return [r, b === undefined ? p[a] : p[a][b === 're' ? 0 : b === 'im' ? 1 : +b]];
      })));
      p.step(x[t] || 0);
    }
    return out;
  }
  /* what the units do in clock t: {input, 1, 2, 3, 4, output} -> list of [frame, words that go in, words that come out] */
  function actions(D, t) {
    const at = (s, i) => D.words.findIndex((d) => d.stage === s && d.index === i), out = { input: [], 1: [], 2: [], 3: [], 4: [], output: [] };
    for (let f = 0; f < NF; f++) {
      const u = t - 8 * f;
      if (u >= 0 && u < 8) out.input.push([f, [], [at(0, u)]]);
      for (const [s, k, a, b, sm, df] of D.adds) if (k === u) out[s].push([f, [at(s - 1, a), at(s - 1, b)], [at(s, sm), at(s, df)]]);
      D.words.forEach((d, i) => {
        if (d.stage && d.stage < 4 && d.parents.length === 1 && D.words[at(...d.parents[0])].used === u) out[d.stage].push([f, [at(...d.parents[0])], [i]]);
        if (d.stage === 4 && d.used === u) out.output.push([f, [], [i]]);
      });
      for (const [k, , label, , a, b] of D.turns) if (k === u) out[4].push([f, [at(3, a), at(3, b)], [], label]);
    }
    return out;
  }

  /* ------------------------------------------------------------------------------------ motion */
  const EASE = { io: [0.6, 0, 0.3, 1], o: [0.15, 0.7, 0.35, 1], i: [0.6, 0, 0.9, 0.45] };
  function ease(kind, x) {
    if (x <= 0 || x >= 1) return Math.min(Math.max(x, 0), 1);
    const [x1, y1, x2, y2] = EASE[kind];
    let lo = 0, hi = 1, s = 0.5;
    for (let i = 0; i < 18; i++) {
      s = (lo + hi) / 2;
      if (3 * (1 - s) ** 2 * s * x1 + 3 * (1 - s) * s * s * x2 + s ** 3 < x) lo = s; else hi = s;
    }
    return 3 * (1 - s) ** 2 * s * y1 + 3 * (1 - s) * s * s * y2 + s ** 3;
  }
  const mix = (a, b, f) => a + (b - a) * f;
  const ramp = (u, a, b, kind) => (kind ? ease(kind, (u - a) / (b - a)) : Math.min(Math.max((u - a) / (b - a), 0), 1));
  /* point of the drawn way from a to b */
  function way(a, b, via, t) {
    let c1, c2;
    if (via === 'over') { c1 = [a[0] + 150, a[1]]; c2 = [b[0] - 60, a[1] + 40]; }
    else if (via) { c1 = [0, 1].map((i) => mix(a[i], via[i], 2 / 3)); c2 = [0, 1].map((i) => mix(b[i], via[i], 2 / 3)); }
    else { const m = (a[0] + b[0]) / 2; c1 = [m, a[1]]; c2 = [m, b[1]]; }
    const s = 1 - t;
    return [0, 1].map((i) => s ** 3 * a[i] + 3 * s * s * t * c1[i] + 3 * s * t * t * c2[i] + t ** 3 * b[i]);
  }
  /* place of a word (not a coefficient) at clock u of its frame */
  function place(D, d, u) {
    const y = D.row0 + D.pitch * d.index, n = d.at.length, start = d.born - 1 + d.in[2], go = d.used + 0.34;
    if (u < d.born) return way(d.in, [d.at[0], y], d.in[3], ramp(u, start, d.born));
    if (u < go) {
      const k = Math.min(Math.floor(u - d.born), n - 1), x = d.at[k];
      return [k + 1 < n ? mix(x, d.at[k + 1], ramp(u - d.born - k, 0.45, 1, 'io')) : x, y];
    }
    return way([d.at[n - 1], y], d.out, d.out[3], ramp(u, go, d.used + d.out[2]));
  }

  /* ------------------------------------------------------------------------------------ samples */
  const cosine = (k) => Array.from({ length: 8 }, (_, i) => Math.round(110 * Math.cos((2 * i + 1) * k * Math.PI / 16)));
  const PRESETS = [
    ['photo', 'eight pixels of a photograph', null],
    ['flat', 'all equal', () => Array(8).fill(64)],
    ['ramp', 'a ramp', () => [-105, -75, -45, -15, 15, 45, 75, 105]],
    ['edge', 'an edge', () => [-90, -90, -90, -90, -90, 90, 90, 90]],
    ['pixel', 'one bright pixel', () => [0, 0, 120, 0, 0, 0, 0, 0]],
    ...[1, 2, 3, 4, 5, 6, 7].map((k) => [`cos${k}`, `cosine ${k}`, () => cosine(k)]),
    ['random', 'random', () => Array.from({ length: 8 }, () => Math.floor(Math.random() * 256) - 128)],
  ];

  /* ------------------------------------------------------------------------------------ picture */
  function mount(D, ui) {
    const { h, sv, seg, tipShow, tipHide } = ui;
    const LAST = clocks(D), TAGS = tags(D), [CW, CH] = D.card, Y = (i) => D.row0 + D.pitch * i;
    const still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const st = { w: 12, mode: 'paper', preset: 'photo', frames: D.golden.frames.map((f) => [...f]), c: 17, play: false, stop: null, speed: 1, touched: false };
    let V = [], C = [], REC = [];
    const num = (v, d = 0) => { const s = Math.abs(v).toFixed(d); return (v < 0 && Number(s) !== 0 ? '−' : '') + (d ? s.replace(/\.?0+$/, '') : s); };
    const real = (raw, extra = 0) => raw / 2 ** (st.w - 9 + extra);
    const show = (e, on) => { if (e.vis !== on) { e.vis = on; e.style.display = on ? '' : 'none'; } };
    const hidden = (e) => { e.vis = false; e.style.display = 'none'; return e; };

    /* the static plan and the layers above it */
    const svg = sv('svg', { viewBox: D.view.join(' '), role: 'img', 'aria-label': 'Eight-point DCT pipeline with the words of three frames at the current clock' });
    svg.append(sv('defs', {}, D.color.map((c, f) => sv('radialGradient', { id: `pl-g${f}` },
      sv('stop', { offset: 0, 'stop-color': c, 'stop-opacity': 0.75 }), sv('stop', { offset: 1, 'stop-color': c, 'stop-opacity': 0 })))));
    const plan = sv('g'), layer = sv('g');
    plan.innerHTML = D.plan;                              // drawing of this repository, embedded at build time
    svg.append(plan, layer);
    const units = Object.entries(D.unit).map(([s, x]) => {
      const glow = hidden(sv('circle', { cx: x, cy: D.mid, r: 78 })), disc = hidden(sv('circle', { cx: x, cy: D.mid, r: 37, 'stroke-width': 2.5 }));
      const sign = sv('path', { d: `M${x - 13} ${D.mid - 8}h26M${x} ${D.mid - 21}v26M${x - 13} ${D.mid + 17}h26`, stroke: D.ink, 'stroke-width': 4.5, 'stroke-linecap': 'round', fill: 'none' });
      const hand = sv('circle', { r: 5, fill: D.ink });
      layer.append(glow, disc, sign, hand);
      return { s: +s, x, glow, disc, hand, when: D.adds.filter((a) => a[0] === +s).map((a) => a[1]) };
    });
    const dot = (f, r = 7) => sv('g', {}, sv('circle', { r: r * 2.6, fill: D.color[f], 'fill-opacity': 0.16 }), sv('circle', { r, fill: D.color[f] }));
    const turns = [];
    for (let f = 0; f < NF; f++) {
      for (const [t, , label, deg] of D.turns) {
        const bar = sv('g', {}, sv('circle', { r: 26, fill: `url(#pl-g${f})` }), sv('path', { d: 'M0 -15V15', stroke: D.color[f], 'stroke-width': 3.5 }),
          sv('circle', { cy: -15, r: 7, fill: D.color[f] }), sv('circle', { cy: 15, r: 7, fill: D.color[f] }));
        const txt = sv('text', { x: D.rot[1], y: D.mid + 50, 'text-anchor': 'middle', class: 'pl-t', 'font-size': 16, 'font-weight': 700, fill: D.color[f], text: label });
        layer.append(hidden(bar), hidden(txt));
        turns.push({ t: t + 8 * f, deg, bar, txt });
      }
    }
    /* a card: bars of the recipe, number below */
    function card(color, number) {
      const g = sv('g'), zero = number ? -8 : 0;
      const up = sv('path', { fill: color }), down = sv('path', { fill: color, 'fill-opacity': 0.62 });
      const txt = number ? sv('text', { y: CH / 2 - 6, 'text-anchor': 'middle', class: 'pl-n', 'font-size': 14, 'font-weight': 600, fill: D.ink }) : null;
      g.append(sv('rect', { x: -CW / 2, y: -CH / 2, width: CW, height: CH, rx: 9, fill: '#0e1930', stroke: color, 'stroke-width': 1.6 }),
        sv('path', { d: `M${-(CW - 12) / 2} ${zero}h${CW - 12}`, stroke: color, 'stroke-opacity': 0.45 }), up, down);
      if (txt) g.append(txt);
      g.set = (rec, v) => {
        const m = Math.max(...rec.map(Math.abs)), w = CW - 12, hh = CH - (number ? 24 : 12), p = w / 8, d = ['', ''];
        rec.forEach((r, i) => {
          const b = Math.abs(r) / m * hh / 2;
          if (b >= 0.04 * hh) d[r > 0 ? 0 : 1] += `M${(-w / 2 + p * (i + 0.12)).toFixed(2)} ${zero}h${(p * 0.76).toFixed(2)}v${(r > 0 ? -b : b).toFixed(2)}h${(-p * 0.76).toFixed(2)}z`;
        });
        up.setAttribute('d', d[0]); down.setAttribute('d', d[1]);
        if (txt) txt.textContent = num(v);
      };
      return g;
    }
    const items = [];
    for (let f = 0; f < NF; f++) {
      D.words.forEach((d, i) => {
        const y = Y(d.index), o = { d, i, f, y };
        if (d.stage < 4) {
          o.dot = dot(f); o.card = card(D.color[f], true); o.g = hidden(sv('g', { class: 'pl-w' }, o.dot, o.card));
        } else {
          o.glow = hidden(sv('circle', { cx: D.dock, cy: y, r: 58, fill: `url(#pl-g${f})` }));
          o.dot = hidden(dot(f)); o.wait = hidden(card(D.dim[f], false)); o.card = hidden(card(D.color[f], false));
          o.wait.setAttribute('transform', `translate(${D.dock} ${y})`);
          o.txt = hidden(sv('text', { x: D.dock + CW / 2 + 10, y: y + 15, class: 'pl-n', 'font-size': 19, 'font-weight': 700, fill: D.color[f] }));
          o.g = sv('g', { class: 'pl-w' }, o.glow, o.dot, o.wait, o.card, o.txt);
        }
        const over = (ev) => tipShow(ev.clientX, ev.clientY, `${nameOf(d)}, frame ${f + 1}`, describe(i, f));
        o.g.addEventListener('pointermove', over); o.g.addEventListener('pointerdown', over); o.g.addEventListener('pointerleave', tipHide);
        layer.append(o.g);
        items.push(o);
      });
    }
    const tiles = Array.from({ length: 8 }, (_, i) => {
      const e = sv('rect', { x: D.tile - 19, y: Y(i) - 19, width: 38, height: 38, rx: 7, 'stroke-width': 2.4 });
      layer.append(e);
      return e;
    });

    function describe(i, f) {
      const d = D.words[i], rows = [{ name: 'value', value: num(real(V[f][i]), 3) }];
      if (d.parents.length) {
        rows.push({ name: 'made from', value: d.parents.map(([s, k]) => { const j = D.words.findIndex((q) => q.stage === s && q.index === k); return `${nameOf(D.words[j])} = ${num(real(V[f][j]), 3)}`; }).join(', ') });
        const t = REC[d.stage][d.index].map((r, n) => (Math.abs(r) < 5e-4 ? '' : `${r < 0 ? '−' : '+'} ${Math.abs(r).toFixed(3).replace(/0+$/, '').replace(/\.$/, '')}·x${n}`)).filter(Boolean).join(' ');
        rows.push({ name: `= ${t.replace(/^\+ /, '')}` });
      }
      return rows;
    }

    function draw() {
      const c = st.c;
      for (const u of units) {
        let t = null, f = 0;                              // clock and frame of the operation that the unit does now
        for (const q of u.when) for (let g = 0; g < NF; g++) if (c >= q + 8 * g - 0.1 && c < q + 8 * g + 0.9) { t = q + 8 * g; f = g; }
        show(u.glow, t !== null); show(u.disc, t !== null);
        if (t !== null) {                                 // ready when the clock begins, bright when the words meet
          const k = c - t, level = k < 0.5 ? 0.5 * ramp(k, -0.1, 0) : k < 0.68 ? mix(0.5, 1, ramp(k, 0.5, 0.68, 'o')) : 1 - ramp(k, 0.72, 0.9);
          u.glow.setAttribute('fill', `url(#pl-g${f})`); u.glow.setAttribute('opacity', level);
          u.disc.setAttribute('fill', D.dim[f]); u.disc.setAttribute('stroke', D.color[f]); u.disc.setAttribute('opacity', Math.min(1, 2 * level));
        }
        const n = Math.floor(c + 0.2), a = ((n - 1 + ramp(c, n - 0.2, n, 'o') - D.offset[u.s]) * 45 - 67.5) * Math.PI / 180;
        u.hand.setAttribute('cx', u.x + 46 * Math.cos(a)); u.hand.setAttribute('cy', D.mid + 46 * Math.sin(a));
      }
      for (const r of turns) {
        const u = c - r.t, on = u >= 0.72 && u < 3.32;
        show(r.bar, on); show(r.txt, u >= 1.5 && u < 2.6);
        if (!on) continue;
        const [a, b, e] = D.rot, x = u < 1.45 ? mix(a - 14, a, ramp(u, 0.72, 1, 'io')) : u < 2.45 ? mix(a, b, ramp(u, 1.45, 2, 'io')) : mix(b, e, ramp(u, 2.45, 3, 'io'));
        r.bar.setAttribute('transform', `translate(${x} ${D.mid + 6})rotate(${r.deg * ramp(u, 1.45, 2.6, 'io')})`);
        r.bar.setAttribute('opacity', u < 0.95 ? ramp(u, 0.72, 0.95) : 1 - ramp(u, 3.15, 3.32));
        r.txt.setAttribute('opacity', u < 1.7 ? ramp(u, 1.5, 1.7) : 1 - ramp(u, 2.4, 2.6));
      }
      for (const o of items) {
        const { d } = o, u = c - 8 * o.f;
        if (d.stage < 4) {
          const on = u >= d.born - 1 + d.in[2] && u < d.used + d.out[2];
          show(o.g, on);
          if (!on) continue;
          const [x, y] = place(D, d, u), go = d.used + 0.34;
          o.g.setAttribute('transform', `translate(${x.toFixed(2)} ${y.toFixed(2)})`);
          o.dot.setAttribute('opacity', u < d.born ? 1 - ramp(u, d.born - 0.22, d.born) : ramp(u, go, d.used + 0.5));
          const s = u < d.born ? mix(0.25, 1, ramp(u, d.born - 0.35, d.born, 'o')) : mix(1, 0.2, ramp(u, go, d.used + 0.56, 'i'));
          o.card.setAttribute('transform', `scale(${s.toFixed(3)})`);
          o.card.setAttribute('opacity', u < d.born ? ramp(u, d.born - 0.35, d.born - 0.12) : 1 - ramp(u, d.used + 0.42, d.used + 0.56));
        } else {
          const t = d.used, end = o.f + 1 < NF ? t + 8 : 1e9, fly = u >= d.in[2] && u < d.ready;
          show(o.dot, fly); show(o.wait, u >= d.ready && u < t); show(o.card, u >= t && u < end); show(o.txt, u >= t && u < end); show(o.glow, u >= t && u < t + 0.9);
          if (fly) { const [x, y] = way(d.in, [D.dock - CW / 2, o.y], d.in[3], ramp(u, d.in[2], d.ready)); o.dot.setAttribute('transform', `translate(${x.toFixed(2)} ${y.toFixed(2)})`); }
          if (u >= t && u < t + 0.9) o.glow.setAttribute('opacity', 0.95 * (1 - ramp(u, t, t + 0.9, 'i')));
          if (u >= t) o.card.setAttribute('transform', `translate(${D.dock} ${o.y})scale(${mix(1.18, 1, ramp(u, t, t + 0.5, 'o')).toFixed(3)})`);
        }
      }
      const f = Math.min(Math.max(Math.floor((c + 0.9) / 8), 0), NF - 1);
      tiles.forEach((e, i) => {
        const g = st.frames[f][i] + 128;
        e.setAttribute('fill', `rgb(${g},${g},${g})`); e.setAttribute('stroke', D.color[f]);
        e.setAttribute('opacity', mix(1, 0.28, ramp(c, 8 * f + i - 0.45, 8 * f + i + 0.1)));
      });
      const t = Math.min(Math.floor(c + 1e-6), LAST);
      seek.value = String(c); big.textContent = String(Math.min(t, LAST));
      if (t !== drawn) { drawn = t; panel(t); }
    }

    /* ---- what happens now, and the registers */
    const doing = [['input', 'Input'], ['1', 'Stage 1'], ['2', 'Stage 2'], ['3', 'Stage 3'], ['4', 'Rotation unit'], ['output', 'Output']]
      .map(([k, t]) => { const b = h('span'); return { k, b, el: h('div', { class: 'pl-do' }, h('i', { text: t }), b) }; });
    const cells = Object.fromEntries(REGS.map((r) => {
      const w = h('b'), v = h('span');
      return [r, { el: h('div', { class: 'pl-r' }, h('i', { text: r }), w, v), w, v }];
    }));
    let drawn = -1;
    function panel(t) {
      const A = actions(D, t), word = (i, f) => `${nameOf(D.words[i])} = ${num(real(V[f][i]), 3)}`;
      for (const { k, b: box, el } of doing) {
        box.replaceChildren(...A[k].map(([f, a, b, label]) => h('span', { style: `--fc:${D.color[f]}` },
          k === 'input' || k === 'output' ? word(b[0], f)
            : k === '4' ? `turns ${nameOf(D.words[a[0]])}, ${nameOf(D.words[a[1]])} by ${label}`
              : a.length === 1 ? `${nameOf(D.words[a[0]])} passes: ${word(b[0], f)}`
                : `${nameOf(D.words[a[k === '3' ? 1 : 0]])} ± ${nameOf(D.words[a[k === '3' ? 0 : 1]])}: ${word(b[0], f)}, ${word(b[1], f)}`)));   // stage 3: later − earlier
        el.classList.toggle('on', A[k].length > 0);
      }
      const G = Model.constants(st.mode).u8.G;
      for (const r of REGS) {
        const tag = TAGS[t][r], o = cells[r], wide = r.startsWith('PA') || r.startsWith('PB');
        o.el.className = `pl-r${tag ? '' : ' empty'}${tag && t - 8 * tag[1] > D.words[tag[0]].used ? ' old' : ''}`;
        o.el.style.setProperty('--fc', tag ? D.color[tag[1]] : 'transparent');
        o.w.textContent = tag ? nameOf(D.words[tag[0]]) : '';
        o.v.textContent = tag ? num(real(C[t][r], wide ? G : 0), wide ? 1 : 3) : '';
      }
    }

    /* ---- controls */
    const touch = (fn) => (...a) => { st.touched = true; fn(...a); };
    const playBtn = h('button', { class: 'btn pl-play', type: 'button' }, 'Play');
    const big = h('b', { class: 'pl-clock', text: '0' });
    const seek = h('input', { type: 'range', min: 0, max: LAST, step: 'any', value: 0, 'aria-label': 'Clock' });
    const pos = (a, b) => `left:${100 * a / LAST}%;width:${100 * (b - a) / LAST}%`;
    const track = h('div', { class: 'pl-track' },
      [0, 1, 2].map((f) => [h('i', { style: `${pos(8 * f, 8 * f + 8)};background:${D.color[f]}` }), h('i', { class: 'out', style: `${pos(D.latency + 8 * f, D.latency + 8 * f + 8)};background:${D.color[f]}` })]), seek);
    let raf = 0, before = 0;
    function run(now) {
      raf = 0;
      if (!st.play) return;
      const dt = Math.min(now - before, 100) / 1000;
      before = now;
      st.c += dt * st.speed * (st.stop === null ? 1.15 : 1.6);
      if (st.stop !== null && st.c >= st.stop) { st.c = st.stop; set(false); }
      if (st.c >= LAST + 2) st.c = 0;
      draw();
      if (st.play) raf = requestAnimationFrame(run);
    }
    function set(on, stop = null) {
      st.play = on; st.stop = stop;
      const label = on && stop === null ? 'Pause' : 'Play';
      if (playBtn.textContent !== label) playBtn.textContent = label;
      if (on && !raf) { before = performance.now(); raf = requestAnimationFrame(run); }
    }
    function step(d) {
      const t = d > 0 ? Math.floor(st.c + 1e-6) + 1 : Math.ceil(st.c - 1e-6) - 1;
      set(false);
      if (d > 0 && !still && t <= LAST) { set(true, t); return; }
      st.c = Math.min(Math.max(t, 0), LAST); draw();
    }
    playBtn.addEventListener('click', touch(() => { if (!st.play && st.c >= LAST) st.c = 0; set(!(st.play && st.stop === null)); }));
    seek.addEventListener('input', touch(() => { set(false); st.c = Number(seek.value); draw(); }));
    seek.addEventListener('change', () => { st.c = Math.round(st.c); draw(); });
    const keys = touch((ev) => {
      if (ev.key === ' ') set(!st.play); else if (ev.key === 'ArrowRight') step(1); else if (ev.key === 'ArrowLeft') step(-1); else return;
      ev.preventDefault();
    });
    seek.addEventListener('keydown', keys);
    const screen = h('div', { class: 'pl-screen', tabindex: 0, 'aria-label': 'Picture of the pipeline. Space plays, the arrow keys step one clock.' }, svg);
    screen.addEventListener('keydown', keys);

    const pick = h('select', { 'aria-label': 'Samples' }, PRESETS.map(([k, t]) => h('option', { value: k }, t)), h('option', { value: 'own', hidden: true }, 'your own'));
    const inputs = Array.from({ length: 8 }, (_, i) => {
      const r = h('input', { type: 'range', min: -128, max: 127, step: 1, 'aria-label': `Sample x${i}` }), v = h('b');
      r.addEventListener('input', touch(() => {
        const f = st.frames[0].map((x, k) => (k === i ? Number(r.value) : x));
        st.frames = [f, [...f], [...f]]; pick.value = 'own'; compute();
      }));
      return { r, v, el: h('label', { class: 'pl-x' }, h('i', { text: `x${i}` }), r, v) };
    });
    pick.addEventListener('change', touch(() => {
      const p = PRESETS.find((q) => q[0] === pick.value);
      if (!p) return;
      const f = p[2] && p[2]();
      st.frames = f ? [f, [...f], [...f]] : D.golden.frames.map((q) => [...q]);
      compute();
    }));

    function compute() {
      const c = Model.constants(st.mode);
      V = st.frames.map((f) => values(D, f, st.w, c)); C = contents(D, st.frames, st.w, c); REC = Model.recipes8(c);
      for (const o of items) {
        const rec = REC[o.d.stage][o.d.index], v = real(V[o.f][o.i]);
        o.card.set(rec, v);
        if (o.wait) { o.wait.set(rec, v); o.txt.textContent = num(v); }
      }
      inputs.forEach((q, i) => { q.r.value = String(st.frames[0][i]); q.v.textContent = num(st.frames[0][i]); });
      drawn = -1; draw();
    }
    compute();
    if (!still && typeof IntersectionObserver !== 'undefined') {
      new IntersectionObserver((es) => {
        const on = es[es.length - 1].intersectionRatio > 0.45;
        if (on && !st.touched) { st.touched = true; st.c = 0; set(true); } else if (!on && st.play) set(false);
      }, { threshold: [0, 0.5] }).observe(screen);
    }
    return h('div', { class: 'pl' }, screen,
      h('div', { class: 'pl-bar' }, playBtn,
        h('span', { class: 'seg' }, h('button', { class: 'btn', type: 'button', 'aria-label': 'One clock back', onclick: touch(() => step(-1)) }, '−1'),
          h('button', { class: 'btn', type: 'button', 'aria-label': 'One clock forward', onclick: touch(() => step(1)) }, '+1')),
        h('span', { class: 'pl-now' }, 'clock ', big), track, seg('Speed', [[0.4, 'slow'], [1, 'normal'], [2.5, 'fast']], st.speed, (v) => { st.speed = v; })),
      h('div', { class: 'pl-doing' }, doing.map((o) => o.el)),
      h('div', { class: 'pl-set' }, h('div', { class: 'ctl' }, h('label', {}, 'Samples ', pick),
        seg('W', [8, 12, 16].map((w) => [w, String(w)]), st.w, (v) => { st.w = v; compute(); }),
        seg('Constants', [['paper', "paper's"], ['fine', 'fine']], st.mode, (v) => { st.mode = v; compute(); })),
      h('div', { class: 'pl-xs' }, inputs.map((q) => q.el))),
      h('div', { class: 'pl-banks' }, BANKS.map(([t, rs]) => h('div', { class: 'pl-bank' }, h('h4', { text: t }), h('div', {}, rs.map((r) => cells[r].el))))));
  }

  return { NF, REGS, nameOf, clocks, values, tags, contents, actions, place, mount };
})(typeof Model !== 'undefined' ? Model : require('./model.js'));
if (typeof module !== 'undefined') module.exports = Player;
