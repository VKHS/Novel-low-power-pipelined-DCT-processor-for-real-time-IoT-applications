/* Results page: renders the artifact data (evidence.json, the vector files) and re-runs the checks
   that can run in a browser.  Text from the data is always inserted with textContent. */
(() => {
'use strict';

const EV = JSON.parse(document.getElementById('evidence').textContent);
const VEC = JSON.parse(document.getElementById('vectors').textContent);
const FPGA = JSON.parse(document.getElementById('fpga').textContent);
if (FPGA) {                                         // measured Vivado figures present: the pending claim is no longer pending
  const c = EV.claims.find((x) => x.basis === 'pending');
  if (c) {
    c.basis = 'measured';
    c.claim = `Vivado results of this repository's RTL (${FPGA.device}, ${FPGA.tool}; ${FPGA.config}): ${FPGA.dsp} DSP, ${FPGA.lut} LUT, ${FPGA.ff} FF, ${Math.round(FPGA.fmax_mhz)} MHz maximum clock, ${FPGA.power_mw} mW.`;
    c.evidence = 'artifact/data/fpga_measured.json, read from the Vivado reports';
  }
}
const SVGNS = 'http://www.w3.org/2000/svg';
const MODES = ['paper', 'fine'];
const MODE_NAME = { paper: "paper's constants", fine: 'fine constants' };
const MODE_CLS = { paper: '1', fine: '2' };
/* ---------------------------------------------------------------- DOM helpers ---------- */
function put(e, props, kids) {
  for (const [k, v] of Object.entries(props || {})) {
    if (v === false || v === null || v === undefined) continue;
    if (k === 'class') e.setAttribute('class', v);
    else if (k === 'text') e.textContent = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? '' : String(v));
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid === null || kid === undefined || kid === false) continue;
    e.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return e;
}
const h = (tag, props, ...kids) => put(document.createElement(tag), props, kids);
const sv = (tag, props, ...kids) => put(document.createElementNS(SVGNS, tag), props, kids);
const $ = (id) => document.getElementById(id);

const fx = (x, d = 2) => Number(x).toFixed(d);
const int = (x) => Number(x).toLocaleString('en-US');
const pct = (x, d = 0) => `${(100 * x).toFixed(d)} %`;
const sci = (x) => Number(x).toExponential(2);
const sign = (x, d = 2) => (x >= 0 ? '+' : '−') + Math.abs(x).toFixed(d);
const SUP = { '-': '⁻', 0: '⁰', 1: '¹', 2: '²', 3: '³', 4: '⁴', 5: '⁵', 6: '⁶', 7: '⁷', 8: '⁸', 9: '⁹' };
const pow10 = (v) => `10${String(Math.round(Math.log10(v))).split('').map((c) => SUP[c]).join('')}`;

const ICONS = {
  check: 'M3 8.5l3.3 3.3L13 4.6',
  cross: 'M4 4l8 8M12 4l-8 8',
  built: 'M3.5 3.5h9v9h-9z',
  live: 'M5 3.2l7.2 4.8L5 12.8z',
  ci: 'M8 3a5 5 0 100 10A5 5 0 008 3zM8 5.5V8l2 1.2',
  paper: 'M4.5 2.5h5l2.5 2.5v8.5h-7.5zM6.5 8h3.5M6.5 10.5h3.5',
  pending: 'M8 3a5 5 0 100 10A5 5 0 008 3zM8 5v3.2l2.2 1.3',
  run: 'M3 8a5 5 0 105-5',
  tool: 'M9.6 6.4a3 3 0 10-4-4l1.9 1.9-1.8 1.8-1.9-1.9a3 3 0 004 4l4.4 4.4 1.8-1.8z',
};
function icon(name, fill) {
  return sv('svg', { viewBox: '0 0 16 16', 'aria-hidden': 'true' },
    sv('path', { d: ICONS[name], fill: fill ? 'currentColor' : 'none', stroke: 'currentColor',
                 'stroke-width': 1.7, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }));
}
const BASIS = {
  built: ['built', 'built here', false], live: ['live', 'live in this page', true],
  ci: ['ci', 'checked in CI', false], paper: ['paper', 'quoted from the paper', false],
  tool: ['tool', 'measured with open tools', false],
  measured: ['built', 'measured with Vivado', true], pending: ['pending', 'pending', false],
};
function chip(kind, label) {
  const [ic, text, fill] = BASIS[kind];
  return h('span', { class: `chip ${kind}` }, icon(ic, fill), label || text);
}
function status(kind, text) {            // pass | fail | run | caught
  return h('span', { class: `st ${kind}` }, icon(kind === 'fail' ? 'cross' : kind === 'run' ? 'run' : 'check'), text);
}

/* ---------------------------------------------------------------- tooltip -------------- */
const tip = h('div', { class: 'tip', role: 'tooltip' });
document.body.append(tip);
function tipShow(x, y, head, rows) {
  tip.replaceChildren();
  if (head) tip.append(h('div', { class: 't-h', text: head }));
  for (const r of rows) {
    tip.append(h('div', { class: 't-r' },
      r.cls ? sv('svg', { width: 12, height: 4, 'aria-hidden': 'true' }, sv('line', { x1: 0, x2: 12, y1: 2, y2: 2, class: `ln ${r.cls}` })) : null,
      h('span', { text: r.name }), r.value !== undefined ? h('b', { text: r.value }) : null));
  }
  tip.classList.add('on');
  const w = tip.offsetWidth, hgt = tip.offsetHeight;
  let left = x + 14, top = y + 14;
  if (left + w > window.innerWidth - 8) left = x - w - 14;
  if (top + hgt > window.innerHeight - 8) top = y - hgt - 14;
  tip.style.left = `${Math.max(8, left)}px`;
  tip.style.top = `${Math.max(8, top)}px`;
}
const tipHide = () => tip.classList.remove('on');
const tipAtEl = (el, head, rows) => { const r = el.getBoundingClientRect(); tipShow(r.left + r.width / 2, r.top, head, rows); };

/* ---------------------------------------------------------------- scales and ticks ----- */
function niceStep(range, n) {
  const raw = range / n, p = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / p;
  return (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * p;
}
function ticksLinear(lo, hi, n) {
  const step = niceStep(hi - lo, n), out = [];
  for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + 1e-9; v += step) out.push(Math.round(v / step) * step);
  return out;
}
const lin = (d0, d1, r0, r1) => (v) => r0 + ((v - d0) / (d1 - d0)) * (r1 - r0);

/* ---------------------------------------------------------------- figure + card -------- */
function figure(draw, minW = 280) {
  const box = h('div', { class: minW > 280 ? 'fig scroll' : 'fig' });
  let last = 0;
  const render = () => {
    const w = Math.floor(box.clientWidth);
    if (w < 40 || w === last) return;
    last = w;
    box.replaceChildren(draw(Math.max(minW, w)));
  };
  if (typeof ResizeObserver !== 'undefined') new ResizeObserver(render).observe(box);
  else window.addEventListener('resize', render);
  box.render = () => { last = 0; render(); };
  requestAnimationFrame(render);
  return box;
}
function tableEl(t, cls) {
  const ths = t.head.map((c, i) => h('th', { class: t.num && t.num.includes(i) ? 'n' : '' }, c));
  const rows = t.rows.map((r) => h('tr', { class: r.hl ? 'hl' : '' },
    (r.cells || r).map((c, i) => h('td', { class: t.num && t.num.includes(i) ? 'n' : '' }, c))));
  return h('div', { class: 'tw' }, h('table', { class: cls || '' }, h('thead', {}, h('tr', {}, ths)), h('tbody', {}, rows)));
}
/* card({title, sub, legend:[{cls,text,kind}], fig, table, note}) */
function card(o) {
  const body = o.fig || h('div');
  let view = null;
  const kids = [];
  const head = h('header', {}, h('div', {}, h('h3', { text: o.title }), o.sub ? h('div', { class: 'sub', text: o.sub }) : null));
  if (o.table && o.fig) {
    const btn = h('button', { class: 'btn', type: 'button', 'aria-pressed': 'false' }, 'Table view');
    view = tableEl(o.table);
    view.hidden = true;
    btn.addEventListener('click', () => {
      const on = btn.getAttribute('aria-pressed') !== 'true';
      btn.setAttribute('aria-pressed', String(on));
      btn.textContent = on ? 'Chart view' : 'Table view';
      view.hidden = !on;
      body.hidden = on;
      if (!on && body.render) body.render();
    });
    head.append(btn);
  }
  kids.push(head);
  if (o.legend) {
    kids.push(h('div', { class: 'legend' }, o.legend.map((l) => h('span', {},
      h('i', { class: `${l.kind || ''}`, style: l.kind ? `background:${l.color || 'var(--ink-2)'}` : `border-top-color:${l.color || 'var(--ink-2)'}${l.dash ? ';border-top-style:dashed' : ''}` }, null),
      l.text))));
  }
  kids.push(body);
  if (view) kids.push(view);
  if (o.extra) kids.push(o.extra);
  if (o.note) kids.push(h('p', { class: 'note' }, o.note));
  return h('div', { class: 'card', id: o.id }, kids);
}
const legendKey = (cls, text, kind, dash) => ({ text, kind, dash, color: cls === 'g' ? 'var(--ink-2)' : `var(--s${cls})` });

/* ---------------------------------------------------------------- chart primitives ----- */
function axes(svg, g) {
  /* g: {x0, x1, y0, y1 (pixel box), xt:[{v,label}], yt:[{v,label}], sx, sy, xTitle, yTitle} */
  for (const t of g.yt) {
    const y = g.sy(t.v);
    svg.append(sv('line', { x1: g.x0, x2: g.x1, y1: y, y2: y, class: 'gridline' }),
               sv('text', { x: g.x0 - 8, y: y + 4, 'text-anchor': 'end', class: 'chart-text', text: t.label }));
  }
  svg.append(sv('line', { x1: g.x0, x2: g.x1, y1: g.y1, y2: g.y1, class: 'axisline' }));
  for (const t of g.xt) {
    svg.append(sv('text', { x: g.sx(t.v), y: g.y1 + 18, 'text-anchor': 'middle', class: 'chart-text', text: t.label }));
  }
  if (g.xTitle) svg.append(sv('text', { x: (g.x0 + g.x1) / 2, y: g.y1 + 36, 'text-anchor': 'middle', class: 'chart-text', text: g.xTitle }));
  if (g.yTitle) svg.append(sv('text', { x: g.x0 - 8, y: g.y0 - 10, 'text-anchor': 'start', class: 'chart-text', text: g.yTitle }));
}

/* Line chart over a shared categorical/numeric x list.
   o: {xs, series:[{name, cls, values, width?, label?}], y:{min,max,fmt}, xTitle, yTitle, height, refs:[{y,label,cls}], xFmt, valFmt} */
function lineChart(o) {
  return (W) => {
    const H = o.height || 320, wide = W >= 560;
    const m = { l: 48, r: wide ? (o.rightPad || 112) : 14, t: 26, b: 44 };
    const x0 = m.l, x1 = W - m.r, y0 = m.t, y1 = H - m.b;
    const sx = lin(o.xs[0], o.xs[o.xs.length - 1], x0 + 6, x1 - 6), sy = lin(o.y.min, o.y.max, y1, y0);
    const svg = sv('svg', { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': o.aria || o.yTitle || 'chart', tabindex: 0 });
    axes(svg, {
      x0, x1, y0, y1, sx, sy, xTitle: o.xTitle, yTitle: o.yTitle,
      xt: o.xs.map((v) => ({ v, label: (o.xFmt || String)(v) })),
      yt: ticksLinear(o.y.min, o.y.max, 6).map((v) => ({ v, label: (o.y.fmt || String)(v) })),
    });
    for (const r of o.refs || []) {
      const right = r.side === 'r';
      svg.append(sv('line', { x1: x0, x2: x1, y1: sy(r.y), y2: sy(r.y), class: `ref ${r.cls}` }),
                 sv('text', { x: right ? x1 - 6 : x0 + 6, y: sy(r.y) - 5, 'text-anchor': right ? 'end' : 'start', class: 'chart-text', text: wide || !r.short ? r.label : r.short }));
    }
    for (const s of o.series) {
      const pts = s.values.map((v, i) => [sx(o.xs[i]), sy(v)]);
      svg.append(sv('polyline', { points: pts.map((p) => p.join(',')).join(' '), class: `ln ${s.cls}${s.dash ? ' dash' : ''}`, style: s.width ? `stroke-width:${s.width}` : null }));
      if (!s.noMarkers) for (const p of pts) svg.append(sv('circle', { cx: p[0], cy: p[1], r: 4, class: `${s.cls.replace('c', 'f')} ring` }));
      if (wide && s.label !== false) {
        const e = pts[pts.length - 1];
        svg.append(sv('text', { x: e[0] + 10, y: e[1] + 4, class: 'chart-text ink b', text: s.label || s.name }));
      }
    }
    const cross = sv('line', { y1: y0, y2: y1, class: 'cross', visibility: 'hidden' });
    svg.append(cross);
    let cur = -1;
    const show = (i, ev, el) => {
      cur = i;
      cross.setAttribute('x1', sx(o.xs[i])); cross.setAttribute('x2', sx(o.xs[i])); cross.setAttribute('visibility', 'visible');
      const rows = o.tipRows ? o.tipRows(i) : o.series.map((s) => ({ name: s.name, cls: s.cls, value: (o.valFmt || String)(s.values[i]) }));
      const head = `${o.xTitle ? o.xTitle + ' ' : ''}${(o.xFmt || String)(o.xs[i])}`;
      if (ev) tipShow(ev.clientX, ev.clientY, head, rows); else tipAtEl(svg, head, rows);
    };
    const hide = () => { cross.setAttribute('visibility', 'hidden'); tipHide(); cur = -1; };
    const hit = sv('rect', { x: x0, y: y0, width: x1 - x0, height: y1 - y0, class: 'hit' });
    hit.addEventListener('pointermove', (ev) => {
      const r = svg.getBoundingClientRect(), px = ev.clientX - r.left;
      let best = 0, bd = 1e9;
      o.xs.forEach((v, i) => { const d = Math.abs(sx(v) - px); if (d < bd) { bd = d; best = i; } });
      show(best, ev);
    });
    hit.addEventListener('pointerleave', hide);
    svg.append(hit);
    svg.addEventListener('keydown', (ev) => {
      if (ev.key === 'ArrowRight') show(Math.min(o.xs.length - 1, cur + 1), null);
      else if (ev.key === 'ArrowLeft') show(Math.max(0, cur < 0 ? 0 : cur - 1), null);
      else if (ev.key === 'Escape') hide();
      else return;
      ev.preventDefault();
    });
    svg.addEventListener('blur', hide);
    return svg;
  };
}

/* Grouped columns: o: {cats, series:[{name,cls,values}], y:{min,max,fmt}, yTitle, height, valFmt, catTitle} */
function groupedBars(o) {
  return (W) => {
    const H = o.height || 300, m = { l: 52, r: 14, t: 26, b: 44 };
    const x0 = m.l, x1 = W - m.r, y0 = m.t, y1 = H - m.b;
    const sy = lin(o.y.min, o.y.max, y1, y0);
    const slot = (x1 - x0) / o.cats.length, n = o.series.length;
    const bw = Math.min(16, Math.max(6, (slot - 14) / n - 2)), gap = 2;
    const svg = sv('svg', { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': o.aria || o.yTitle });
    axes(svg, { x0, x1, y0, y1, sx: (i) => x0 + slot * (i + 0.5), sy, yTitle: o.yTitle, xt: o.cats.map((c, i) => ({ v: i, label: c })), xTitle: o.catTitle,
                yt: ticksLinear(o.y.min, o.y.max, 5).map((v) => ({ v, label: (o.y.fmt || String)(v) })) });
    o.cats.forEach((c, i) => {
      const cx = x0 + slot * (i + 0.5), gw = n * bw + (n - 1) * gap;
      o.series.forEach((s, j) => {
        const v = s.values[i], top = sy(Math.max(o.y.min, v)), bx = cx - gw / 2 + j * (bw + gap), r = Math.min(4, bw / 2, y1 - top);
        const d = `M${bx},${y1}V${top + r}Q${bx},${top} ${bx + r},${top}H${bx + bw - r}Q${bx + bw},${top} ${bx + bw},${top + r}V${y1}Z`;
        svg.append(sv('path', { d, class: s.cls.replace('c', 'f') }));
      });
      const band = sv('rect', { x: cx - slot / 2, y: y0, width: slot, height: y1 - y0, class: 'hit mark', tabindex: 0, 'aria-label': `${c}: ` + o.series.map((s) => `${s.name} ${(o.valFmt || String)(s.values[i])}`).join(', ') });
      const rows = o.series.map((s) => ({ name: s.name, cls: s.cls, value: (o.valFmt || String)(s.values[i]) }));
      band.addEventListener('pointermove', (ev) => tipShow(ev.clientX, ev.clientY, c, rows));
      band.addEventListener('pointerleave', tipHide);
      band.addEventListener('focus', () => tipAtEl(band, c, rows));
      band.addEventListener('blur', tipHide);
      svg.append(band);
    });
    return svg;
  };
}

/* Scatter with a nearest-point hit layer.  o: {points:[{x,y,cls,r,shape,label,tip:{head,rows}}], x:{min,max,fmt,log}, y:{min,max,fmt,log}, ...} */
function scatter(o) {
  return (W) => {
    const H = o.height || 340, m = { l: 58, r: 16, t: 26, b: 46 };
    const x0 = m.l, x1 = W - m.r, y0 = m.t, y1 = H - m.b;
    const f = (a) => (a.log ? Math.log10 : (v) => v);
    const sx = lin(f(o.x)(o.x.min), f(o.x)(o.x.max), x0 + 6, x1 - 6), sy = lin(f(o.y)(o.y.min), f(o.y)(o.y.max), y1, y0);
    const px = (v) => sx(f(o.x)(v)), py = (v) => sy(f(o.y)(v));
    const svg = sv('svg', { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': o.aria || o.yTitle });
    const yt = o.y.log
      ? Array.from({ length: Math.log10(o.y.max / o.y.min) + 1 }, (_, i) => o.y.min * Math.pow(10, i)).map((v) => ({ v, label: o.y.fmt(v) }))
      : ticksLinear(o.y.min, o.y.max, 5).map((v) => ({ v, label: o.y.fmt(v) }));
    axes(svg, { x0, x1, y0, y1, sx: px, sy: py, xTitle: o.xTitle, yTitle: o.yTitle, xt: ticksLinear(o.x.min, o.x.max, 8).map((v) => ({ v, label: o.x.fmt(v) })), yt });
    for (const l of o.lines || []) {
      svg.append(sv('polyline', { points: l.pts.map((p) => `${px(p[0])},${py(p[1])}`).join(' '), class: `ln ${l.cls}`, style: 'stroke-width:1.5' }));
    }
    const pts = o.points.map((p) => ({ ...p, X: px(p.x), Y: py(p.y) }));
    for (const p of pts.filter((q) => !q.top)) svg.append(markOf(p));
    for (const p of pts.filter((q) => q.top)) svg.append(markOf(p));
    for (const p of pts.filter((q) => q.label)) {
      svg.append(sv('text', { x: p.X + (p.dx ?? 10), y: p.Y + (p.dy ?? 4), class: 'chart-text ink b', 'text-anchor': p.anchor || 'start', text: p.label }));
    }
    const hit = sv('rect', { x: x0, y: y0, width: x1 - x0, height: y1 - y0, class: 'hit' });
    const ring = sv('circle', { r: 9, fill: 'none', class: 'ci-ink', 'stroke-width': 1.5, visibility: 'hidden', 'pointer-events': 'none' });
    hit.addEventListener('pointermove', (ev) => {
      const r = svg.getBoundingClientRect(), qx = ev.clientX - r.left, qy = ev.clientY - r.top;
      let best = null, bd = 1e9;
      for (const p of pts) { const d = (p.X - qx) ** 2 + (p.Y - qy) ** 2; if (d < bd) { bd = d; best = p; } }
      if (best && bd < 40 * 40) {
        ring.setAttribute('cx', best.X); ring.setAttribute('cy', best.Y); ring.setAttribute('visibility', 'visible');
        tipShow(ev.clientX, ev.clientY, best.tip.head, best.tip.rows);
      } else { ring.setAttribute('visibility', 'hidden'); tipHide(); }
    });
    hit.addEventListener('pointerleave', () => { ring.setAttribute('visibility', 'hidden'); tipHide(); });
    svg.append(ring, hit);
    return svg;
  };
  function markOf(p) {
    if (p.shape === 'diamond') {
      const r = p.r || 6;
      return sv('path', { d: `M${p.X},${p.Y - r}L${p.X + r},${p.Y}L${p.X},${p.Y + r}L${p.X - r},${p.Y}Z`, class: `${p.fill || 'fi'} ring` });
    }
    return sv('circle', { cx: p.X, cy: p.Y, r: p.r || 4, class: `${p.fill || 'fg'} ring`, style: p.opacity ? `opacity:${p.opacity}` : null });
  }
}

/* ================================================================================= live checks */
/* ================================================================================= live checks */
const MAN = JSON.parse(VEC['manifest.json']);
const VSETS = Object.keys(MAN);
const SUFFIX = { in: 'in.txt', out: 'out.txt', stim: 'stim.hex', expect: 'expect.hex' };
const KIND = { dct8: '8-point, streamed', dct2d8: '8 × 8 2-D, streamed', dct16: '16-point, per frame' };
const STREAM = VSETS.filter((n) => MAN[n].kind !== 'dct16');
const WORDS = (n) => MAN[n].outputs ?? MAN[n].frames * MAN[n].n;
const LIVE = { sets: null, faults: [], manifest: null, consts: null, ms: 0, pass: null };
const tick = () => new Promise((r) => setTimeout(r, 0));
const P2 = (s) => Math.pow(2, s);
const cloneJson = (o) => JSON.parse(JSON.stringify(o));
const sameSet = (x, y) => x.length === y.length && x.every((v) => y.includes(v));
const close = (a, b) => Math.abs(a - b) <= 1e-9 + 2e-6 * Math.abs(b);

function liveFaults() {
  const tab = (f) => { const t = cloneJson(Model.TABLES); f(t); return t; };
  const halfUp = (z, s) => { const q = Math.floor(z / P2(s)); return z - q * P2(s) >= P2(s - 1) ? q + 1 : q; };
  const byMode = (m) => VSETS.filter((n) => MAN[n].mode === m);
  const negIm = (r) => { r.im = r.im.map(([sh, g]) => [sh, -g]); };
  return [
    { layer: 'constant', name: 'COR.2 uses the Gaussian integer 50 + j20 instead of 50 + j21', exercised: byMode('paper'),
      opts: { over: (c, m) => { if (m === 'paper') c.rot[2].b = 20; } } },
    { layer: 'constant', name: 'x″4 and x″7 scaled by 0.1010₂ instead of 0.1011₂', exercised: byMode('paper'),
      opts: { over: (c, m) => { if (m === 'paper') c.ss2 = [[1, 1], [3, 1]]; } } },
    { layer: 'constant', name: 'RSD-1 without the negation of X7', exercised: byMode('paper'),
      opts: { over: (c, m) => { if (m === 'paper') negIm(c.rot[1]); } } },
    { layer: 'constant', name: 'fine constants: COR.3 scale-down without its last term', exercised: byMode('fine'),
      opts: { over: (c, m) => { if (m === 'fine') { c.rot[3].re.pop(); c.rot[3].im.pop(); } } } },
    { layer: 'constant', name: '16-point O3 without the negation of its imaginary part', exercised: VSETS.filter((n) => MAN[n].kind === 'dct16'),
      opts: { over: (c) => negIm(c.rot16[3]) } },
    { layer: 'rounding', name: 'safe scaling ÷2 truncates instead of OR-ing the dropped bit into the LSB', slot: 'vn', alt: (z) => Math.floor(z / 2) },
    { layer: 'rounding', name: '√2/2 products rounded half to even instead of half to odd', slot: 'rho', alt: Model.rne },
    { layer: 'rounding', name: 'rotation outputs rounded half up instead of half to even', slot: 'rne', alt: halfUp },
    { layer: 'schedule', name: 'stage 1 sends x′7 in the slot of x′0 (register R1 instead of R2)', exercised: STREAM,
      opts: { tables: tab((t) => { t.s1Out[0] = 'R1'; }) } },
    { layer: 'schedule', name: 'stage 3 sends x‴7 before x‴4', exercised: STREAM,
      opts: { tables: tab((t) => { [t.s3Out[0], t.s3Out[1]] = [t.s3Out[1], t.s3Out[0]]; }) } },
    { layer: 'schedule', name: 'stage 4 starts COR.1 with delay tap 1 instead of tap 4', exercised: STREAM,
      opts: { tables: tab((t) => { t.s4Start[5] = [1, 0]; }) } },
    { layer: 'schedule', name: 'stage 4 takes X7 from delay tap 9 instead of tap 7', exercised: STREAM,
      opts: { tables: tab((t) => { t.s4Out[7] = 'DL8'; }) } },
    { layer: 'schedule', name: 'clock enable tied high: the pipeline runs on through input pauses',
      exercised: STREAM.filter((n) => Model.pauses(VEC.sets[n].stim) > 0), opts: { ignoreEnable: true } },
  ];
}
/* where a rounding rule matters: count the operations at which the faulty rule gives another value */
function differing(f) {
  const base = Model[f.slot], counts = {};
  for (const n of VSETS) {
    let k = 0;
    const spy = (...a) => { const x = base(...a); if (f.alt(...a) !== x) k += 1; return x; };
    Model.replay(MAN[n], VEC.sets[n], { round: { [f.slot]: spy } });
    counts[n] = k;
  }
  return counts;
}
function checkConstants() {
  const rows = [];
  for (const m of MODES) {
    for (const r of Model.analyse(m)) {
      const e = EV.constants[m].rotations.find((x) => x.k === r.k);
      rows.push({ mode: m, k: r.k, js: r, ok: close(r.angleErr, e.angle_err_rad) && close(r.gainErr, e.gain_err) });
    }
  }
  const fig = EV.constants.fig6_note.map((f) => {
    const r = Model.CONST.paper.rot[f.k];
    const U = f.rsu_fig6.reduce((a, s) => a + P2(-s), 0), D = f.rsd_fig6.reduce((a, s) => a + P2(s), 0);
    const prod = U * Math.hypot(r.a, r.b) * D, s = Math.round(Math.log2(prod / Model.GAIN[f.k]));
    const rel = prod / P2(s) / Model.GAIN[f.k] - 1;
    return { k: f.k, rel, s, ok: D === f.D_fig6 && s === f.best_shift && close(rel, f.relative_error) };
  });
  return { rows, fig, ok: rows.every((r) => r.ok) && fig.every((f) => f.ok) };
}
async function runLive(onProgress) {
  const t0 = performance.now();
  onProgress('hashing and replaying the vector sets');
  await tick();
  const sets = {};
  for (const n of VSETS) {
    const f = VEC.sets[n], dig = {};
    let match = 0, nf = 0;
    for (const [k, suf] of Object.entries(SUFFIX)) {
      if (f[k] === undefined) continue;
      nf += 1;
      dig[suf] = Sha256.hex(f[k]);
      if (dig[suf] === EV.vectors.sets[n].files[suf].sha256) match += 1;
    }
    sets[n] = { replay: Model.replay(MAN[n], f), digests: dig, match, nfiles: nf };
    sets[n].ok = sets[n].replay.ok && match === nf;
  }
  LIVE.sets = sets;
  LIVE.manifest = { got: Sha256.hex(VEC['manifest.json']), want: EV.vectors.manifest.sha256 };
  onProgress('injecting faults');
  await tick();
  LIVE.faults = liveFaults().map((f) => {
    let counts = null, exercised = f.exercised;
    if (f.slot) { counts = differing(f); exercised = VSETS.filter((n) => counts[n] > 0); }
    const opts = f.slot ? { round: { [f.slot]: f.alt } } : f.opts;
    const failing = VSETS.filter((n) => {
      try { return !Model.replay(MAN[n], VEC.sets[n], opts).ok; } catch (e) { return true; }
    });
    return { layer: f.layer, name: f.name, failing, exercised, counts, caught: failing.length > 0,
             inside: failing.every((n) => exercised.includes(n)), exact: sameSet(failing, exercised) };
  });
  onProgress('recomputing the rotation constants');
  await tick();
  LIVE.consts = checkConstants();
  LIVE.ms = performance.now() - t0;
  LIVE.setsOk = VSETS.every((n) => LIVE.sets[n].ok) && LIVE.manifest.got === LIVE.manifest.want;
  LIVE.faultsOk = LIVE.faults.every((f) => f.caught && f.inside);
  LIVE.pass = LIVE.setsOk && LIVE.faultsOk && LIVE.consts.ok;
  document.body.dataset.live = LIVE.pass ? 'pass' : 'fail';
  return LIVE;
}

/* ================================================================================= sections */
const X = EV.experiments, CA = EV.compact;
const A1 = EV.accuracy_1d, PH = EV.photos, LAD = EV.ladder, CMP = EV.compression, IMP = EV.implementation, OV = EV.overflow;
const WS = [8, 9, 10, 11, 12, 13, 14, 15, 16];
const WSI = [8, 10, 12, 14, 16];
const code = (t) => h('code', { text: t });
const countBasis = (b) => EV.claims.filter((c) => c.basis === b).length;
const LIVE_OF = { C1: 'vectors', C5: 'constants', C6: 'vectors', C8: 'vectors', C11: 'faults' };
const sqnr = (n, m, w) => A1.rows.find((r) => r.n === n && r.mode === m && r.w === w).sqnr;
const nice = (name) => name.replace(/_/g, ' ');
const primes = (t) => String(t).replace(/'''/g, '‴').replace(/''/g, '″').replace(/'/g, '′');
const mn = (t) => String(t).replace(/-/g, '−');
const fxm = (x, d) => mn(fx(x, d));
const scim = (x) => mn(sci(x));
const pctm = (x, d) => mn(pct(x, d));
const dif = (x, d) => (Math.abs(x) < 0.5 * Math.pow(10, -d) ? fx(0, d) : sign(x, d));
const PAPER_F8 = EV.paper.table3.Proposed[5], PAPER_F16 = EV.paper.table4.Proposed[5];

function seg(label, options, cur, onChange) {
  const btns = options.map(([v, t]) => h('button', { class: 'btn', type: 'button', 'aria-pressed': String(v === cur) }, t));
  btns.forEach((b, i) => b.addEventListener('click', () => {
    btns.forEach((x, j) => x.setAttribute('aria-pressed', String(j === i)));
    onChange(options[i][0]);
  }));
  return h('span', { class: 'row', style: 'gap:8px' }, h('span', { text: label }), h('span', { class: 'seg', role: 'group', 'aria-label': label }, btns));
}
function hoverable(el, head, rows) {
  el.addEventListener('pointermove', (ev) => tipShow(ev.clientX, ev.clientY, head, rows));
  el.addEventListener('pointerleave', tipHide);
  el.addEventListener('focus', () => tipAtEl(el, head, rows));
  el.addEventListener('blur', tipHide);
  return el;
}
function heatCell(t, text, head, rows) {
  const td = h('td', { class: `cell ${t > 0.55 ? 'hi' : 'lo'}`, text, tabindex: 0,
    style: `background: color-mix(in oklab, var(--seq-hi) ${(Math.max(0, Math.min(1, t)) * 100).toFixed(0)}%, var(--seq-lo))` });
  return hoverable(td, head, rows);
}

/* ---- hero -------------------------------------------------------------------------------- */
function renderHero() {
  const C = EV.meta.citation;
  $('cite').append(`${C.authors}. ${C.title}. ${C.journal} ${C.volume}, ${C.article} (${C.year}). `,
    h('a', { href: `https://doi.org/${C.doi}`, rel: 'noopener' }, `doi:${C.doi}`), ' · ',
    h('a', { href: EV.meta.repository, rel: 'noopener' }, EV.meta.repository.replace('https://', '')));
  const words = VSETS.reduce((s, n) => s + WORDS(n), 0);
  const num = h('div', { class: 'hero-num', text: '…' });
  const tiles = [
    ['vec', 'golden vector sets reproduced in this browser'], ['flt', 'injected faults caught by the vectors'],
    ['ovf', 'configurations scanned, no word overflows'], ['img', 'photographs, plus a ladder from QCIF to 1080p'],
  ].map(([id, label]) => h('div', { class: 'stat' }, h('b', { id: `stat-${id}`, text: '…' }), h('span', { text: label })));
  $('hero').append(
    h('div', {}, num, h('div', { class: 'hero-cap', text: `of ${int(words)} output words reproduced bit for bit, and on the expected clock, by a model written for this page` })),
    ...tiles);
  $('stat-ovf').textContent = `${OV.rows.filter((r) => r.failures === 0).length} / ${OV.rows.length}`;
  $('stat-img').textContent = String(PH.images.length);
  const nb = countBasis('built'), nc = countBasis('ci'), nt = countBasis('tool'), np = countBasis('paper'), nm = countBasis('measured'), nq = countBasis('pending');
  $('hero-lede').textContent = `${EV.claims.length} claims, each with its evidence and the command that reproduces it: ${nb} computed in this build, ${nt} measured with open tools or on public data, ${nc} checked by CI jobs, ${np} quoted from the paper${nm ? `, ${nm} measured with Vivado` : ''}${nq ? `, ${nq} pending a measurement (the figures of Vivado)` : ''}.`;
  return () => {
    const okWords = VSETS.filter((n) => LIVE.sets[n].ok).reduce((a, n) => a + WORDS(n), 0);
    num.textContent = int(okWords);
    $('stat-vec').textContent = `${VSETS.filter((n) => LIVE.sets[n].ok).length} / ${VSETS.length}`;
    $('stat-flt').textContent = `${LIVE.faults.filter((f) => f.caught).length} / ${LIVE.faults.length}`;
  };
}

/* ---- claims ------------------------------------------------------------------------------ */
function renderClaims() {
  const host = $('claims-card');
  const liveChips = [];
  const tbody = h('tbody');
  let cur = 'all';
  const matches = (c) => cur === 'all' || c.basis === cur || (cur === 'live' && LIVE_OF[c.id]);
  const fill = () => {
    tbody.replaceChildren();
    liveChips.length = 0;
    for (const c of EV.claims.filter(matches)) {
      const pend = c.basis === 'pending';
      const chips = [BASIS[c.basis] ? chip(c.basis) : status('fail', c.basis)];
      if (LIVE_OF[c.id]) { const lc = chip('live'); liveChips.push([lc, LIVE_OF[c.id]]); chips.push(lc); }
      tbody.append(h('tr', {},
        h('td', { class: 'nowrap', text: c.id }),
        h('td', { class: `claim${pend ? ' pending-ink' : ''}`, text: c.claim }),
        h('td', {}, h('div', { class: 'row' }, chips)),
        h('td', { class: 'small', 'data-label': 'Evidence', text: c.evidence }),
        h('td', { class: 'cmd small', 'data-label': 'Run' }, code(c.reproduce))));
    }
    paintLive();
  };
  const keys = ['all', 'built', 'live', 'tool', 'ci', 'paper', 'measured', 'pending'].filter((k) => k === 'all' || k === 'live' || countBasis(k) > 0);
  const buttons = keys.map((k) => {
    const n = k === 'all' ? EV.claims.length : k === 'live' ? EV.claims.filter((c) => LIVE_OF[c.id]).length : countBasis(k);
    return h('button', { class: 'btn', type: 'button', 'aria-pressed': String(k === 'all') }, `${k === 'all' ? 'All' : BASIS[k][1]} (${n})`);
  });
  buttons.forEach((b, i) => b.addEventListener('click', () => {
    cur = keys[i];
    buttons.forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    fill();
  }));
  host.append(h('div', { class: 'row' }, buttons),
    h('div', { class: 'tw' }, h('table', { class: 'fixed' },
      h('colgroup', {}, ['46px', '40%', '150px', '22%', 'auto'].map((w) => h('col', { style: `width:${w}` }))),
      h('thead', {}, h('tr', {}, ['ID', 'Claim', 'Basis', 'Evidence', 'Reproduce'].map((t) => h('th', { text: t })))), tbody)));
  function paintLive() {
    for (const [el, kind] of liveChips) {
      const res = LIVE.pass === null ? null : kind === 'vectors' ? LIVE.setsOk : kind === 'faults' ? LIVE.faultsOk : LIVE.consts.ok;
      el.replaceChildren(icon(res === false ? 'cross' : 'live', res !== false), res === null ? 'live: running' : res ? 'live: pass' : 'live: FAIL');
      el.className = `chip live${res === false ? ' pending' : ''}`;
    }
  }
  fill();
  return paintLive;
}

/* ---- verification panel ------------------------------------------------------------------- */
function renderVerify() {
  const host = $('verify-body');
  const prog = h('span', { class: 'sub' });
  const btn = h('button', { class: 'btn', type: 'button' }, 'Run again');
  const vec = h('div'), flt = h('div'), py = h('div');
  const head = (t, s) => h('header', {}, h('div', {}, h('h3', { text: t }), h('div', { class: 'sub', text: s })));
  host.append(
    h('div', { class: 'row', style: 'margin-bottom:12px' }, btn, prog),
    h('div', { class: 'card' }, head('Golden vector sets',
      'The files the RTL, HLS and MATLAB test benches read. Their SHA-256 is computed here and compared with the digest recorded at build time; then the page model replays every set, clock by clock for the streamed sets (input pauses included) and frame by frame for the 16-point sets.'), vec),
    h('div', { class: 'card' }, head('Can the vectors fail? Deliberate faults in the page model',
      'Each fault changes one constant, rounding rule or schedule entry. The vectors must notice it, and only sets in which the fault changes a value may fail.'), flt),
    h('div', { class: 'card' }, head('The same test in Python, and second routes',
      'Recorded when the page was built: faults injected into the Python bit-accurate and cycle-accurate models, and checks that reach the same numbers another way.'), py));
  const fill = () => {
    vec.replaceChildren(tableEl({
      head: ['Set', 'Transform', 'Constants', 'W', 'Frames', 'Words', 'Pauses', 'SHA-256', 'Replay'], num: [3, 4, 5, 6],
      rows: VSETS.map((n) => {
        const s = LIVE.sets[n], e = MAN[n], r = s.replay;
        const where = e.kind === 'dct16' ? `${int(r.words)} words` : `${int(r.words)} words, first at clock ${r.first} (expected ${r.expectedFirst})`;
        return [code(n), KIND[e.kind], MODE_NAME[e.mode], e.w, int(e.frames), int(WORDS(n)),
                e.kind === 'dct16' ? '–' : int(Model.pauses(VEC.sets[n].stim)),
                status(s.match === s.nfiles ? 'pass' : 'fail', `${s.match}/${s.nfiles} files`),
                status(r.ok ? 'pass' : 'fail', r.ok ? where : `${int(r.mismatches)} mismatches; ${where}`)];
      }),
    }), h('p', { class: 'note' }, status(LIVE.manifest.got === LIVE.manifest.want ? 'pass' : 'fail',
      `vectors/manifest.json: SHA-256 ${LIVE.manifest.got.slice(0, 16)}… ${LIVE.manifest.got === LIVE.manifest.want ? 'matches' : 'differs from'} the build record.`)));
    const exactAll = LIVE.faults.every((f) => f.exact);
    flt.replaceChildren(tableEl({
      head: ['Layer', 'Fault', 'Sets where it changes a value', 'Sets that fail', 'Verdict'],
      rows: LIVE.faults.map((f) => [f.layer, f.name,
        h('span', { class: 'small', text: f.counts ? f.exercised.map((n) => `${n} (${int(f.counts[n])})`).join(', ') || 'none' : `${f.exercised.length}: ${f.exercised.join(', ')}` }),
        h('span', { class: 'small', text: `${f.failing.length} of ${VSETS.length}` }),
        status(f.caught && f.inside ? 'caught' : 'fail', !f.caught ? 'not noticed' : !f.inside ? 'fails a set it does not touch' : f.exact ? 'caught by exactly those sets' : 'caught')]),
    }), h('p', { class: 'note' },
      'For a rounding fault the third column counts the operations at which the faulty rule gives another value than the correct one: a set in which no such operation occurs cannot fail. At W ≥ 11 the inputs carry enough zero fraction bits that the ÷2 of stages 2 and 3 is exact in the 8-point sets; the 2-D sets exercise it through the column pass. ',
      exactAll ? 'Every fault is noticed by exactly the sets in which it changes a value.' : 'A fault that changes a value in a set can still leave that set\'s outputs unchanged, when a later rounding absorbs the difference; such sets are listed but do not fail.'));
    const C = EV.controls;
    py.replaceChildren(
      tableEl({ head: ['Layer', 'Fault in the Python models', 'Sets that fail', 'Verdict'],
        rows: C.map((c) => [c.layer, c.fault, h('span', { class: 'small', text: `${c.failing.length}: ${c.failing.join(', ')}` }), status(c.detected ? 'caught' : 'fail', c.detected ? 'caught' : 'missed')]) }),
      h('div', { style: 'margin-top:12px' }, EV.cross_checks.map((c) => h('div', {}, status(c.ok ? 'pass' : 'fail', c.check), h('span', { class: 'muted small', text: `  ${c.detail}` })))));
    prog.textContent = `${LIVE.pass ? 'all checks pass' : 'a check failed'} · ${LIVE.ms.toFixed(0)} ms`;
  };
  return { fill, prog, btn };
}

/* ---- accuracy ---------------------------------------------------------------------------- */
function renderAccuracy() {
  const host = $('accuracy-body');
  const lim = EV.ss2_limit;
  const sq = (n) => card({
    title: `${n}-point transform: SQNR against word length W`,
    sub: `${int(A1.inputs)} random 8-bit frames; reference: the double-precision DCT scaled like the processor's output`,
    legend: [legendKey(MODE_CLS.paper, MODE_NAME.paper), legendKey(MODE_CLS.fine, MODE_NAME.fine)],
    fig: figure(lineChart({
      xs: WS, xTitle: 'W', yTitle: 'SQNR (dB)', y: { min: 20, max: 100, fmt: String }, height: 300, rightPad: 70,
      series: MODES.map((m) => ({ name: MODE_NAME[m], cls: `c${MODE_CLS[m]}`, values: WS.map((w) => sqnr(n, m, w)), label: m })),
      refs: n === 8 ? [{ y: lim.exact, cls: 'cg', side: 'r', label: `paper's rotations with √2/2 exact: ${fx(lim.exact, 1)} dB`, short: `√2/2 exact ${fx(lim.exact, 1)}` }] : [],
      valFmt: (v) => `${fx(v, 2)} dB`,
    })),
    table: { head: ['W', ...MODES.map((m) => MODE_NAME[m])], num: [0, 1, 2], rows: [...WS, 24].map((w) => [w, ...MODES.map((m) => fx(sqnr(n, m, w), 2))]) },
  });
  const meanOf = (n, m, w, key) => {
    const rs = PH.rows.filter((r) => r.n === n && r.mode === m && r.w === w);
    if (key === 'psnr') {
      const fin = rs.filter((r) => !r.exact);
      return { v: fin.length ? fin.reduce((a, r) => a + r.psnr, 0) / fin.length : null, exact: rs.length - fin.length, of: rs.length };
    }
    return { v: rs.reduce((a, r) => a + r[key], 0) / rs.length };
  };
  const ss = (n) => {
    const tab = n === 8 ? 'table6' : 'table7';
    return card({
      title: `${n} × ${n} blocks: mean SSIM of the reconstructed photographs`,
      sub: `this repository: ${PH.images.length} photographs below; the paper: Table ${n === 8 ? 6 : 7}, BSD-100 (quoted)`,
      legend: [legendKey(MODE_CLS.paper, `this repository, ${MODE_NAME.paper}`), legendKey('g', `paper, Table ${n === 8 ? 6 : 7} (quoted)`, '', true)],
      fig: figure(lineChart({
        xs: WSI, xTitle: 'W', yTitle: 'SSIM', y: { min: 0.5, max: 1, fmt: (v) => fx(v, 1) }, height: 300, rightPad: 16,
        series: [{ name: `this repository, ${MODE_NAME.paper}`, cls: `c${MODE_CLS.paper}`, values: WSI.map((w) => meanOf(n, 'paper', w, 'ssim').v), label: false },
                 { name: `Table ${n === 8 ? 6 : 7} (paper)`, cls: 'cg', dash: true, values: EV.paper[tab].Proposed, label: false }],
        valFmt: (v) => fx(v, 4),
      })),
      table: { head: ['W', ...MODES.map((m) => MODE_NAME[m]), `Table ${n === 8 ? 6 : 7} (paper, BSD-100)`], num: [0, 1, 2, 3],
               rows: WSI.map((w, i) => [w, ...MODES.map((m) => fx(meanOf(n, m, w, 'ssim').v, 4)), fx(EV.paper[tab].Proposed[i], 3)]) },
    });
  };
  const psnrRows = WSI.map((w) => [w, ...[8, 16].flatMap((n) => MODES.map((m) => {
    const r = meanOf(n, m, w, 'psnr');
    return r.v === null ? 'exact (all)' : `${fx(r.v, 2)}${r.exact ? ` (exact on ${r.exact})` : ''}`;
  }))]);
  const plateau = WS.find((w) => sqnr(8, 'paper', 16) - sqnr(8, 'paper', w) < 0.1);
  const exactFrom = (n) => WSI.find((w) => PH.rows.filter((r) => r.n === n && r.mode === 'fine' && r.w === w).every((r) => r.exact));
  const ex8 = exactFrom(8), ex16 = exactFrom(16);
  const exText = ex8 || ex16 ? ` and reach exact 8-bit reconstruction of every photograph${ex8 ? ` from W = ${ex8} on with 8 × 8 blocks` : ''}${ex8 && ex16 ? ' and' : ''}${ex16 ? ` from W = ${ex16} on with 16 × 16 blocks` : ''}` : '';
  host.append(h('div', { class: 'grid2' }, sq(8), sq(16)), h('div', { class: 'grid2' }, ss(8), ss(16)),
    card({ title: 'Mean PSNR of the reconstructed photographs (dB)', sub: 'reconstruction: double-precision inverse DCT of the processor\'s coefficients, rounded to 8 bits', fig: null,
      extra: tableEl({ head: ['W', '8 × 8, paper\'s', '8 × 8, fine', '16 × 16, paper\'s', '16 × 16, fine'], num: [0, 1, 2, 3, 4], rows: psnrRows }),
      note: `With the paper's constants the 8-point SQNR stops rising at W = ${plateau} (${fx(sqnr(8, 'paper', plateau), 1)} dB): the stage-3 scaling of x″4 and x″7 by 0.1011₂ = 0.6875 instead of √2/2 (−2.8 %) sets the level (${fx(lim['0.1011_2'], 1)} dB in floating point; ${fx(lim.exact, 1)} dB with √2/2 exact and the paper's rotations). The fine constants remove that limit${exText}. The paper's SSIM values are averages over BSD-100; the repository's are over the photographs listed below, SSIM of the 8-bit reconstruction against the original.` }));
}

/* ---- photographs and sizes --------------------------------------------------------------- */
function renderPhotos() {
  const host = $('photos-body');
  const st = { n: 8, mode: 'paper', metric: 'psnr' };
  const box = h('div');
  const paint = () => {
    const rows = PH.rows.filter((r) => r.n === st.n && r.mode === st.mode);
    const val = (r) => (st.metric === 'psnr' ? (r.exact ? null : r.psnr) : r.ssim);
    const vals = rows.map(val).filter((v) => v !== null);
    const lo = Math.min(...vals), hi = Math.max(...vals);
    const head = h('tr', {}, h('th', { text: 'Photograph' }), h('th', { text: 'Size' }), WSI.map((w) => h('th', { text: `W = ${w}` })));
    const body = PH.images.map((im) => h('tr', {}, h('th', { text: nice(im.name) }), h('td', { class: 'small nowrap', text: `${im.shape[1]} × ${im.shape[0]}` }),
      WSI.map((w) => {
        const r = rows.find((q) => q.image === im.name && q.w === w), v = val(r);
        const t = v === null ? 1 : hi > lo ? (v - lo) / (hi - lo) : 1;
        const text = v === null ? 'exact' : st.metric === 'psnr' ? fx(v, 1) : fx(v, 4);
        return heatCell(t, text, `${nice(im.name)}, ${st.n} × ${st.n}, ${MODE_NAME[st.mode]}, W = ${w}`, [
          { name: 'PSNR', value: r.exact ? '∞ (exact reconstruction)' : `${fx(r.psnr, 2)} dB` }, { name: 'SSIM', value: fx(r.ssim, 5) },
          { name: 'coefficient error (RMS, pixel units)', value: fx(r.coef_err_rms, 4) }]);
      })));
    box.replaceChildren(h('div', { class: 'tw' }, h('table', { class: 'heat' }, h('thead', {}, head), h('tbody', {}, body))));
  };
  const ctl = h('div', { class: 'ctl' },
    seg('Blocks', [[8, '8 × 8'], [16, '16 × 16']], st.n, (v) => { st.n = v; paint(); }),
    seg('Constants', MODES.map((m) => [m, MODE_NAME[m]]), st.mode, (v) => { st.mode = v; paint(); }),
    seg('Measure', [['psnr', 'PSNR (dB)'], ['ssim', 'SSIM']], st.metric, (v) => { st.metric = v; paint(); }));
  paint();
  host.append(card({ title: 'Photographs at their own sizes', sub: `${PH.images.length} photographs from ${Math.min(...PH.images.map((i) => i.shape[0] * i.shape[1])).toLocaleString('en-US')} to ${Math.max(...PH.images.map((i) => i.shape[0] * i.shape[1])).toLocaleString('en-US')} pixels; luma of the colour images; sizes that are not multiples of the block are padded by repeating the edge`,
    fig: null, extra: h('div', {}, ctl, box),
    note: 'Colour runs from the lowest to the highest value shown. "exact" marks a reconstruction equal to the original in every pixel (PSNR infinite). All are scikit-image sample images.' }));

  /* resolution ladder */
  const SIZES = ['QCIF', 'CIF', 'VGA', '720p', '1080p'];
  const SRC = [...new Set(LAD.rows.map((r) => r.source))];
  const lst = { n: 8, w: 12, metric: 'psnr' };
  const ladRow = (src, size, n, w) => LAD.rows.find((r) => r.source === src && r.size === size && r.n === n && r.w === w);
  const lfig = figure(lineChart({
    xs: [0, 1, 2, 3, 4], xFmt: (i) => SIZES[i], xTitle: '', height: 290, rightPad: 16,
    get yTitle() { return lst.metric === 'psnr' ? 'PSNR (dB)' : 'SSIM'; },
    get y() {
      const v = SRC.flatMap((s) => SIZES.map((z) => { const r = ladRow(s, z, lst.n, lst.w); return lst.metric === 'psnr' ? r.psnr : r.ssim; })).filter((x) => x !== null);
      if (lst.metric === 'psnr') return { min: Math.floor((Math.min(...v) - 1) / 5) * 5, max: Math.ceil((Math.max(...v) + 1) / 5) * 5, fmt: String };
      return { min: Math.max(0, Math.floor((Math.min(...v) - 0.02) * 20) / 20), max: 1, fmt: (x) => fx(x, 2) };
    },
    get series() {
      return SRC.map((s, i) => ({ name: nice(s), cls: `c${i + 1}`, label: false,
        values: SIZES.map((z) => { const r = ladRow(s, z, lst.n, lst.w); return lst.metric === 'psnr' ? r.psnr : r.ssim; }) }));
    },
    valFmt: (v) => (lst.metric === 'psnr' ? `${fx(v, 2)} dB` : fx(v, 4)),
  }));
  const rerender = () => lfig.render();
  const lctl = h('div', { class: 'ctl' },
    seg('Blocks', [[8, '8 × 8'], [16, '16 × 16']], lst.n, (v) => { lst.n = v; rerender(); }),
    seg('W', [8, 12, 16].map((w) => [w, String(w)]), lst.w, (v) => { lst.w = v; rerender(); }),
    seg('Measure', [['psnr', 'PSNR (dB)'], ['ssim', 'SSIM']], lst.metric, (v) => { lst.metric = v; rerender(); }));
  function ladderNote() {
    const span = (n, w, key) => {
      const d = SRC.map((s) => { const a = ladRow(s, 'QCIF', n, w), b = ladRow(s, '1080p', n, w); return [a[key], b[key]]; });
      return d;
    };
    const p8 = SRC.map((s) => SIZES.map((z) => ladRow(s, z, 8, 8).psnr)).flat();
    const s8 = span(8, 8, 'ssim'), p16 = span(8, 16, 'psnr');
    return `With 8 × 8 blocks at W = 8 rounding dominates the error and its size does not depend on the picture: PSNR stays between ${fx(Math.min(...p8), 1)} and ${fx(Math.max(...p8), 1)} dB on every rung, while SSIM falls from QCIF to 1080p (${SRC.map((s, i) => `${nice(s)} ${fx(s8[i][0], 3)} → ${fx(s8[i][1], 3)}`).join(', ')}), because the blocks of a larger frame of the same scene are smoother and the same error is a larger part of their local contrast. From W = 12 on the error of the paper's constants grows with the AC coefficients of a block, and PSNR rises with the frame size (W = 16: ${SRC.map((s, i) => `${nice(s)} ${fx(p16[i][0], 1)} → ${fx(p16[i][1], 1)} dB`).join(', ')}).`;
  }
  const timing = SIZES.map((z) => {
    const r8 = ladRow(SRC[0], z, 8, 12), r16 = ladRow(SRC[0], z, 16, 12);
    const ms = r8.clocks_per_frame / PAPER_F8 / 1e3;   // clocks / MHz = microseconds
    return [z, h('span', { class: 'nowrap', text: `${r8.shape[1]} × ${r8.shape[0]}` }), int(r8.blocks), pct(r8.pad_fraction, 1), int(r16.blocks),
            h('span', { class: 'nowrap', text: `${r16.padded[1]} × ${r16.padded[0]}` }), pct(r16.pad_fraction, 1),
            int(r8.clocks_per_frame), int(r8.first_coefficient_clock), fx(ms, 3), fx(1000 / ms, 1)];
  });
  host.append(card({ title: 'Resolution ladder: the same scenes from QCIF to 1080p (8 × 8 or 16 × 16 blocks, paper\'s constants)', sub: `${SRC.map(nice).join(', ')}: centre crop to the aspect ratio, then Lanczos resampling to each size`,
    fig: lfig, legend: SRC.map((s, i) => legendKey(String(i + 1), nice(s))), extra: h('div', {}, lctl,
      h('details', {}, h('summary', { text: 'All ladder results' }), tableEl({ head: ['Scene', 'Size', 'Blocks', 'W', 'PSNR (dB)', 'SSIM'], num: [3, 4, 5],
        rows: LAD.rows.map((r) => [nice(r.source), r.size, `${r.n} × ${r.n}`, r.w, r.exact ? 'exact' : fx(r.psnr, 2), fx(r.ssim, 4)]) }))),
    note: ladderNote() }),
  card({ title: 'Frame timing of the 8 × 8 processor, and padding', sub: `clock counts from the cycle-accurate model of this repository; the last two columns run those clocks at ${PAPER_F8} MHz, the clock frequency the paper reports for its 8-point design (Table 3, quoted)`,
    fig: null, extra: tableEl({ head: ['Size', 'Pixels', '8 × 8 blocks', 'Padding', '16 × 16 blocks', 'Padded to', 'Padding', 'Clocks per frame', 'First output (clock)', `ms/frame at ${PAPER_F8} MHz`, `frames/s at ${PAPER_F8} MHz`],
      num: [2, 3, 4, 6, 7, 8, 9, 10], rows: timing }),
    note: `The 2-D processor takes one pixel per clock and, after the first ${IMP.latency_2d} clocks, returns one coefficient per clock, so a frame of P padded pixels occupies P clocks. The clock frequency of this repository's RTL is pending (FPGA section); ${PAPER_F8} MHz is the paper's figure for its own 8-point design, whose throughput column reads ${EV.paper.table3.Proposed[4]} Msps. The 16 × 16 columns show the padding only: this repository has no cycle model or RTL of the 16-point processor.` }));

  /* zonal compression */
  const cr = CMP.rows, KS = [...new Set(cr.map((r) => r.keep))];
  const worst = Math.max(...cr.map((q) => Math.abs(q.psnr_hw - q.psnr_float)));
  const crow = [];
  for (const im of [...new Set(cr.map((r) => r.image))]) {
    for (const n of [8, 16]) {
      const rs = KS.map((k) => cr.find((r) => r.image === im && r.n === n && r.keep === k));
      crow.push({ cells: [nice(im), `${n * n}:k`, ...rs.map((r) => h('span', {}, fx(r.psnr_hw, 2), h('span', { class: 'muted small', text: ` (${dif(r.psnr_hw - r.psnr_float, 3)})` }))),
                          ...rs.map((r) => fx(r.ssim_hw, 3))],
                  hl: rs.some((r) => Math.abs(r.psnr_hw - r.psnr_float) === worst) });
    }
  }
  host.append(card({ title: `Zonal compression from the processor's coefficients (W = ${CMP.w}, ${MODE_NAME[CMP.mode]})`, sub: 'the k lowest-frequency coefficients of each block in zig-zag order are kept, the rest set to zero; 64:k for 8 × 8 blocks, 256:k for 16 × 16',
    fig: null, extra: tableEl({ head: ['Photograph', 'Ratio', ...KS.map((k) => `PSNR, k = ${k} (dB)`), ...KS.map((k) => `SSIM, k = ${k}`)], num: [2, 3, 4, 5, 6, 7, 8, 9], rows: crow }),
    note: `In brackets: processor minus double precision, in dB. The highlighted row holds the largest difference (${fx(worst, 3)} dB); at every ratio shown the compression error is far larger than the processor's own rounding error.` }));
}

/* ---- clock by clock ---------------------------------------------------------------------- */
function renderClock() {
  $('clock-body').append(Player.mount(JSON.parse($('flow').textContent), { h, sv, seg, tipShow, tipHide }),
    h('p', { class: 'note' }, 'Fig. 5 pipeline. Colours are the three frames in the pipeline; a grey word has done its work and leaves with the delay line. The boxes below show register contents: F4 and L2 take their words behind the scaling in front of the adder, PA and PB hold the scaled words of the rotation unit. Point at a card for its value and its weights.'));
}

/* ---- pipeline ---------------------------------------------------------------------------- */
function timingDiagram() {
  const S = IMP.stages, T = Model.TABLES, NF = 4, LAT = IMP.latency;
  const t4 = S[3].starts, ncol = LAT + NF * 8 + 1;
  const rows = [{ name: 'input x(n)', cells: [] }];
  for (let t = 0; t < NF * 8; t++) rows[0].cells.push({ t, f: Math.floor(t / 8), lab: String(t % 8), what: `x${t % 8}` });
  const prime = ['′', '″', '‴'];
  S.forEach((s, i) => {
    const T0 = s.starts + s.latency, order = s.output_order.split(' ');
    const row = { name: i < 3 ? `stage ${s.stage} → ${s.stage + 1}` : 'output X(k)', cells: [] };
    for (let t = T0; t < T0 + NF * 8; t++) {
      const idx = (t - T0) % 8, digit = order[idx].replace(/[^0-9]/g, '');
      row.cells.push({ t, f: Math.floor((t - T0) / 8), lab: digit, what: i < 3 ? `x${prime[i]}${digit}` : `X${digit}` });
    }
    if (i === 3) {
      const unit = [['RSU → PA', 1], ['Gaussian rotation → PB', 2], ['RSD → PC', 3]].map(([name, d]) => {
        const r = { name, cells: [], rot: true };
        for (let t = t4; t < t4 + NF * 8; t++) {
          const j = (t - t4) % 8;
          if (T.s4Start[j]) r.cells.push({ t: t + d, f: Math.floor((t - t4) / 8), lab: `C${T.s4Start[j][0]}`, what: `COR.${T.s4Start[j][0]}` });
        }
        return r;
      });
      rows.push(...unit);
    }
    rows.push(row);
  });
  return (W) => {
    const L = W >= 700 ? 150 : 112, cw = Math.max(14, Math.floor((W - L - 8) / ncol)), ch = 22, top = 26;
    const H = top + rows.length * ch + 46, Wd = L + ncol * cw + 8;
    const svg = sv('svg', { width: Wd, height: H, viewBox: `0 0 ${Wd} ${H}`, role: 'img',
      'aria-label': `Timing of four frames through the four stages; first output ${LAT} clocks after the first input` });
    for (let t = 0; t < ncol; t += 4) {
      svg.append(sv('text', { x: L + t * cw + cw / 2, y: top - 9, 'text-anchor': 'middle', class: 'chart-text', text: String(t) }),
                 sv('line', { x1: L + t * cw, x2: L + t * cw, y1: top - 4, y2: top + rows.length * ch, class: 'gridline' }));
    }
    svg.append(sv('text', { x: L - 8, y: top - 9, 'text-anchor': 'end', class: 'chart-text', text: 'clock' }));
    rows.forEach((r, i) => {
      const y = top + i * ch;
      svg.append(sv('text', { x: L - 8, y: y + ch / 2 + 4, 'text-anchor': 'end', class: 'tm-lab', text: r.name }));
      for (const c of r.cells) {
        const g = sv('g', { class: `tm ${r.rot ? 'r ' : ''}${c.f % 2 ? 'b' : 'a'}` },
          sv('rect', { x: L + c.t * cw, y: y + 1, width: cw, height: ch - 2, rx: 3 }),
          sv('text', { x: L + c.t * cw + cw / 2, y: y + ch / 2 + 4, text: cw >= 17 || !r.rot ? c.lab : String(c.lab).slice(1) }));
        hoverable(g, `clock ${c.t}`, [{ name: r.name, value: c.what }, { name: 'frame', value: String(c.f) }]);
        svg.append(g);
      }
    });
    const yb = top + rows.length * ch + 12, x0 = L + cw / 2, x1 = L + LAT * cw + cw / 2;
    svg.append(sv('path', { d: `M${x0},${yb - 6}V${yb}H${x1}V${yb - 6}`, class: 'tm-br' }),
               sv('text', { x: (x0 + x1) / 2, y: yb + 16, 'text-anchor': 'middle', class: 'chart-text ink', text: `${LAT} clocks from x0 to X0 of the same frame` }));
    return svg;
  };
}
function renderPipeline() {
  const host = $('pipeline-body');
  const S = IMP.stages;
  host.append(card({ title: 'Four frames through the pipeline', sub: 'what every stage register sends on, clock by clock; colours alternate per frame, the shared rotation unit is shown in orange',
    fig: figure(timingDiagram(), 760),
    extra: tableEl({ head: ['Stage', 'Controller phase 0 at clock', 'Latency (clocks)', 'Output order', 'Storage'], num: [1, 2],
      rows: S.map((s) => [s.stage, s.starts, s.latency, h('span', { class: 'small', text: primes(s.output_order) }), h('span', { class: 'small', text: s.storage })]) }),
    note: `Stage 1 holds x0 in a seven-word line until x7 arrives; stages 2 and 3 are butterflies with four- and two-word feedback lines; stage 4 starts COR.2, COR.1 and COR.3 at phases 4, 5 and 7 of its controller, so the one rotation unit is busy three clocks in eight and every rotation passes RSU, Gaussian rotation and RSD in three clocks. All registers advance only when the input is valid.` }));
  /* compact architecture */
  const node = (i, neg) => (i === null ? '' : `${neg ? '−' : ''}x‴${'₀₁₂₃₄₅₆₇'[i]}`);
  const NEG = [false, false, true, true, true, true, false, true];
  const REG = { LN3: 'LN (last register)', IN: 'stage input', HA: 'HA', HB: 'HB', HC: 'HC', HD: 'HD' };
  const sched = tableEl({ head: ['Output', 'Phase c', 'Rotation', 'Operand A', 'from', 'Operand B', 'from', 'B', 'Result'], num: [1],
    rows: CA.operands.map((o) => [`X${o.output}`, o.phase, o.k ? `COR.${o.k}` : 'passes', node(o.a_node, NEG[o.a_node]), REG[o.a],
      o.b_node === null ? '' : node(o.b_node, NEG[o.b_node]), o.b ? REG[o.b] : '', o.k ? (o.subtract_b ? 'subtracted' : 'added') : '', o.negate ? 'negated' : 'as it is']) }, 'compact');
  const store = tableEl({ head: ['Signal', ...[0, 1, 2, 3, 4, 5, 6, 7].map((c) => `c = ${c}`)], num: [1, 2, 3, 4, 5, 6, 7, 8],
    rows: Object.entries(CA.control).map(([n, v]) => [code(n), ...v.map((b) => (b ? '1' : h('span', { class: 'muted', text: '0' })))]) }, 'compact');
  host.append(card({ title: 'Compact architecture: one real output per clock', sub: 'the schedule of stage 4: which words the folded rotation unit takes for each output, and from which register', fig: null,
    extra: h('div', {}, sched, h('details', {}, h('summary', { text: 'Control store: every control signal by phase' }), store)),
    note: `The pipeline of Fig. 5 computes both outputs of a rotation at once and rests in five clocks of eight. The compact architecture computes X0 … X7 one after the other on one chain of seven adders (${CA.adder_bits_w8.paper.reduce((a, b) => a + b, 0)} adder bits at W = 8) and drops the output delay lines. Its stages subtract later − earlier, so differences arrive negated and the rounding stage restores the sign. The words and the clocks are those of the pipeline above; this architecture is the default of the RTL (ARCH\u00a0=\u00a01).` }));
  /* registers */
  const st = { w: 12, mode: 'paper', arch: 'compact' };
  const regBox = h('div');
  const paintRegs = () => {
    const R = (st.arch === 'compact' ? CA : IMP).registers[`${st.mode}_w${st.w}`];
    const rows = [];
    let total = 0;
    for (const stg of [1, 2, 3, 4, 0]) {
      const rs = R.filter((r) => r.stage === stg);
      const sub = rs.reduce((a, r) => a + r.total_bits, 0);
      total += sub;
      rs.forEach((r) => rows.push([stg ? `stage ${stg}` : 'control', code(r.name), r.count, r.bits, r.total_bits, h('span', { class: 'small', text: primes(r.role) })]));
      rows.push({ cells: ['', h('b', { text: 'subtotal' }), '', '', h('b', { text: int(sub) }), ''], hl: true });
    }
    rows.push({ cells: [h('b', { text: 'total' }), '', '', '', h('b', { text: int(total) }), h('span', { class: 'small', text: 'flip-flops of the 8-point datapath and control' })], hl: true });
    regBox.replaceChildren(tableEl({ head: ['Stage', 'Register', 'Words', 'Bits each', 'Bits', 'Role'], num: [2, 3, 4], rows }, 'compact'));
  };
  paintRegs();
  const ad = IMP.adders;
  host.append(
    card({ title: 'Registers of the 8-point pipeline', sub: 'every flip-flop of the RTL, by stage', fig: null,
      extra: h('div', {}, h('div', { class: 'ctl' },
        seg('Architecture', [['compact', 'compact'], ['fig5', 'as drawn in Fig. 5']], st.arch, (v) => { st.arch = v; paintRegs(); }),
        seg('W', [8, 12, 16].map((w) => [w, String(w)]), st.w, (v) => { st.w = v; paintRegs(); }),
        seg('Constants', MODES.map((m) => [m, MODE_NAME[m]]), st.mode, (v) => { st.mode = v; paintRegs(); })), regBox),
      note: 'The registers inside the rotation units are wider than W: they carry exact products up to the single rounding at the end.' }),
    card({ title: 'Adders and subtractors of the Fig. 5 pipeline', sub: 'by stage and unit; constant multiplications are shift-and-add', fig: null,
      extra: tableEl({ head: ['Stage', 'Unit', MODE_NAME.paper, MODE_NAME.fine, 'Note'], num: [2, 3],
        rows: [...ad.paper.map((r, i) => [r.stage, r.unit, r.adders, ad.fine[i].adders, h('span', { class: 'small', text: r.note || ad.fine[i].note })]),
               { cells: [h('b', { text: 'total' }), '', h('b', { text: String(ad.paper.reduce((a, r) => a + r.adders, 0)) }), h('b', { text: String(ad.fine.reduce((a, r) => a + r.adders, 0)) }), ''], hl: true }] }, 'compact') }));
  /* switching activity */
  const tg = { w: 12, mode: 'paper' };
  const TG = IMP.toggles;
  const inputs = [...new Set(TG.rows.map((r) => r.input))];
  const tfig = figure(groupedBars({
    cats: ['stage 1', 'stage 2', 'stage 3', 'stage 4'], height: 280, yTitle: 'bit toggles per clock',
    get y() { const mx = Math.max(...TG.rows.map((r) => Math.max(...Object.values(r.per_stage)))); return { min: 0, max: Math.ceil(mx / 20) * 20, fmt: String }; },
    get series() {
      return inputs.map((inp, i) => {
        const r = TG.rows.find((q) => q.input === inp && q.w === tg.w && q.mode === tg.mode);
        return { name: `${inp}: ${fx(r.total, 1)} in all`, cls: `c${i + 1}`, values: [1, 2, 3, 4].map((s) => r.per_stage[String(s)]) };
      });
    },
    valFmt: (v) => fx(v, 1),
  }));
  host.append(card({ title: 'Switching activity of the registers', sub: `cycle-accurate model of the Fig. 5 pipeline, ${int(TG.samples)} samples, Hamming distance between the values of every register on consecutive clocks`,
    legend: inputs.map((inp, i) => legendKey(String(i + 1), inp, 'box')), fig: tfig,
    extra: h('div', { class: 'ctl' },
      seg('W', [8, 12, 16].map((w) => [w, String(w)]), tg.w, (v) => { tg.w = v; tfig.render(); }),
      seg('Constants', MODES.map((m) => [m, MODE_NAME[m]]), tg.mode, (v) => { tg.mode = v; tfig.render(); })),
    note: 'Toggle counts are a proxy for the dynamic power of the registers, not a power measurement. Photograph rows are correlated from sample to sample, so their words change fewer bits than random samples do; stage 4, with its delay lines and the wide registers of the rotation unit, holds most of the switching.' }));
}

/* ---- constants --------------------------------------------------------------------------- */
function renderConstants() {
  const host = $('constants-body');
  const st = { mode: 'paper' };
  const box = h('div');
  const p2 = (s) => (s === 0 ? '1' : `2⁻${String(s).split('').map((c) => SUP[c]).join('')}`);
  const terms = (list) => list.map(([s, g], i) => `${i === 0 ? (g < 0 ? '−' : '') : (g < 0 ? ' − ' : ' + ')}${p2(s)}`).join('');
  const paint = () => {
    const C = EV.constants[st.mode];
    const live = (k) => {
      if (!LIVE.consts) return h('span', { class: 'st run', text: '…' });
      const r = LIVE.consts.rows.find((x) => x.mode === st.mode && x.k === k);
      return status(r.ok ? 'pass' : 'fail', r.ok ? 'recomputed' : 'differs');
    };
    box.replaceChildren(
      tableEl({ head: ['Rotation', 'Inputs → outputs', 'Gaussian integer', 'Angle → realised', 'Angle error (rad)', 'Scale-up U', 'Scale-down D (real part)', 'Gain error', 'Page model'],
        num: [3, 4, 7],
        rows: C.rotations.map((r) => [r.name, h('span', { class: 'nowrap', text: `x‴${r.inputs.join(', x‴')} → X${r.outputs.join(', X')}` }), h('span', { class: 'nowrap', text: `${r.a} ${r.b < 0 ? '−' : '+'} j${Math.abs(r.b)}` }),
          `${fxm(r.angle_deg, 3)}° → ${fxm(r.realised_deg, 3)}°`, scim(r.angle_err_rad), h('span', { class: 'small nowrap', text: terms(r.rsu_terms_list) }),
          h('span', { class: 'small nowrap', text: terms(r.rsd_re_list) }), pctm(r.gain_err, 3), live(r.k)]) }),
      h('h3', { style: 'margin-top:16px', text: '16-point processor: rotations of the shared units' }),
      tableEl({ head: ['Unit', 'Rotation', 'Gaussian integer', 'Angle', 'Angle error (rad)', 'U', 'D', 'Gain needed', 'Gain error'], num: [3, 4, 5, 6, 7, 8],
        rows: C.sixteen.map((r) => [r.unit === 'A' ? 'stage 4 (odd half)' : 'stage 5 (even half)', r.name, `${r.a} ${r.b < 0 ? '−' : '+'} j${Math.abs(r.b)}`, `${fxm(r.angle_deg, 3)}°`, scim(r.angle_err_rad),
          fx(r.U, 5), fx(Math.abs(r.D), 6), fx(r.gain_needed, 4), pctm(r.gain_err, 3)]) }),
      h('p', { class: 'note', text: `${MODE_NAME[st.mode]}: x″4 and x″7 are scaled by ${terms(C.ss2.terms_list)} = ${fx(C.ss2.value, 8)} (${pctm(C.ss2.relative_error, 3)} from √2/2). Guard bits of the scale-up G = ${C.G}, of the scale-down E = ${C.E}; at W = 12 the registers PA and PB are ${C.widths_w12.rsu} and ${C.widths_w12.rot} bits wide.` }));
  };
  paint();
  const fig6 = h('div');
  const paintFig6 = () => {
    const P = EV.constants.paper.rotations;
    fig6.replaceChildren(tableEl({
      head: ['Rotation', 'RSU as drawn', 'RSD as drawn', 'RSD integer', 'Binary point', 'Gain U·|a + jb|·RSD', 'Needed', 'Error', 'RSD used here', 'Error', 'Page model'],
      num: [3, 5, 6, 7, 9],
      rows: EV.constants.fig6_note.map((f) => {
        const r = P.find((x) => x.k === f.k), lv = LIVE.consts && LIVE.consts.fig.find((x) => x.k === f.k);
        const bad = Math.abs(f.relative_error) > 0.01;
        return { cells: [`COR.${f.k}`, h('span', { class: 'small nowrap', text: f.rsu_fig6.map((s) => p2(s)).join(' + ') }), h('span', { class: 'small nowrap', text: `${f.neg_fig6 ? 'NEG, ' : ''}bits ${f.rsd_fig6.join(', ')}` }),
          f.D_fig6, p2(f.best_shift), fx(f.gain_at_best_shift, 4), fx(f.needed, 4), h('span', { class: bad ? 'pending-ink' : '', text: pctm(f.relative_error, 2) }),
          h('span', { class: 'small nowrap', text: terms(r.rsd_re_list) }), pctm(r.gain_err, 3),
          lv ? status(lv.ok ? 'pass' : 'fail', lv.ok ? 'recomputed' : 'differs') : h('span', { class: 'st run', text: '…' })] };
      }) }));
  };
  paintFig6();
  host.append(card({ title: 'Rotation unit of stage 4', sub: 'COR.1 = −π/16 with gain 1, COR.2 = π/8 with gain √2, COR.3 = 3π/16 with gain 1; scale-up, Gaussian-integer rotation and scale-down share one datapath',
    fig: null, extra: h('div', {}, h('div', { class: 'ctl' }, seg('Constants', MODES.map((m) => [m, MODE_NAME[m]]), st.mode, (v) => { st.mode = v; paint(); })), box),
    note: 'The paper\'s constants are those of Table 1 and Fig. 6; the fine constants are a second set chosen for this repository to show where the datapath\'s accuracy ends (Gaussian integers of larger radius, a single power of two for the scale-up). "Page model" compares the angle and gain errors the page model computes from its own transcription of the constants with the build record.' }),
  card({ title: 'Fig. 6 radius scale-down blocks against the gains the flow graph needs', sub: 'U from the RSU shifts as drawn, the RSD shift set read as an integer with its binary point placed where it comes closest to the needed gain', fig: null, extra: fig6,
    note: 'RSU-1, RSU-2, RSU-3 and RSD-1 are used as drawn. RSD-2 and RSD-3 as drawn cannot reach the needed gains at any binary point, so this repository uses the three-term scale-downs in the second-to-last column, which keep the shift-and-add structure of Fig. 6.' }));
  return () => { paint(); paintFig6(); };
}

/* ---- hardware ---------------------------------------------------------------------------- */
const xrow = (rows, o) => rows.find((r) => Object.entries(o).every(([k, v]) => r[k] === v));
function renderHardware() {
  const host = $('hardware-body');
  const cols = ['DSP', 'LUT', 'FF', 'Latency (clocks)', 'Throughput (Msps)', 'Clock (MHz)', 'Power (mW)', 'PDP'];
  const pend = (t) => h('span', { class: 'pending-ink', text: t || 'pending' });
  const S = X.synthesis, P = X.place_route.filter((r) => r.device === 'xc7a50t-1');
  const syn = (d, w, m = 'paper', p = 0) => xrow(S, { design: d, w, mode: m, pipe: p });
  const pnr = (d, p = 0) => xrow(P, { design: d, w: 8, pipe: p });
  const own = (label, d, p) => {
    const a = syn(d, 8, 'paper', p), b = pnr(d, p);
    return { cells: [h('span', {}, label, ' ', chip('tool')), a.dsp, a.lut, a.ff, 19 + p, fx(b.mhz_median, 0), fx(b.mhz_median, 0), pend(), pend()], hl: true };
  };
  const tab = (key, n) => {
    const T = EV.paper[key];
    const rows = Object.entries(T).map(([m, v]) => ({ cells: [m === 'Proposed' ? 'Proposed (paper)' : m, ...v.map((x) => (Number.isInteger(x) ? int(x) : fx(x, 0)))], hl: m === 'Proposed' }));
    if (n === 8) {
      rows.push(own('This RTL, compact', 'compact', 0), own('This RTL, compact, PIPE = 4', 'compact', 4), own('This RTL, as drawn in Fig. 5', 'fig5', 0));
      rows.push({ cells: [h('span', {}, 'This RTL with Vivado ', chip(FPGA ? 'measured' : 'pending')),
        ...(FPGA ? [FPGA.dsp, FPGA.lut, FPGA.ff] : [pend(), pend(), pend()]), '19 … 23',
        FPGA ? fx(FPGA.fmax_mhz, 0) : pend(), FPGA ? fx(FPGA.fmax_mhz, 0) : pend(), FPGA ? FPGA.power_mw : pend(), FPGA ? '' : pend()] });
    } else {
      rows.push({ cells: [h('span', { class: 'muted', text: 'This repository: no 16-point RTL (functional models and HLS only)' }), '', '', '', '', '', '', '', ''] });
    }
    return tableEl({ head: ['Design', ...cols], num: [1, 2, 3, 4, 5, 6, 7, 8], rows });
  };
  const WX = [8, 10, 12, 16], c8 = syn('compact', 8), f8 = syn('fig5', 8), top = Math.ceil(syn('fig5', 16).lut / 400) * 400;
  const conf = [['paper', WX], ['fine', [12, 16]]].flatMap(([m, ws]) => ws.map((w) => [m, w]));
  const lutCard = card({ title: 'LUTs against word length', sub: `Yosys, 7-series cells, the paper's constants; the paper quotes ${EV.paper.table3.Proposed[1]} LUT at W = 8`,
    legend: [legendKey('1', 'compact', 'box'), legendKey('g', 'as drawn in Fig. 5', 'box')],
    fig: figure(groupedBars({ cats: WX.map((w) => `W = ${w}`), height: 280, yTitle: 'LUT', y: { min: 0, max: top, fmt: String },
      series: [{ name: 'compact', cls: 'c1', values: WX.map((w) => syn('compact', w).lut) }, { name: 'as drawn in Fig. 5', cls: 'cg', values: WX.map((w) => syn('fig5', w).lut) }], valFmt: (v) => `${v} LUT` })),
    table: { head: ['Constants', 'W', 'Compact: LUT', 'FF', 'Fig. 5: LUT', 'FF', 'Netlists against the vectors'], num: [1, 2, 3, 4, 5],
      rows: conf.map(([m, w]) => [MODE_NAME[m], w, syn('compact', w, m).lut, syn('compact', w, m).ff, syn('fig5', w, m).lut, syn('fig5', w, m).ff,
        syn('compact', w, m).netlist_simulation && syn('fig5', w, m).netlist_simulation ? 'both pass' : 'FAIL']) },
    note: `W = 8: ${c8.lut} against ${f8.lut} LUT and ${c8.ff} against ${f8.ff} FF. The synthesised netlists ran through the test bench of the RTL and returned every word on the expected clock.` });
  const D = [0, 1, 2, 3, 4];
  const clkCard = card({ title: 'Clock against pipeline depth', sub: `Artix-7 XC7A50T-1, W = 8, placed and routed with nextpnr; median of ${pnr('compact').seeds} seeds`,
    legend: [legendKey('1', 'compact'), legendKey('g', 'reference values', '', true)],
    fig: figure(lineChart({ xs: D, xTitle: 'PIPE', yTitle: 'MHz', y: { min: 100, max: 350, fmt: String }, height: 280, rightPad: 16,
      series: [{ name: 'compact', cls: 'c1', values: D.map((p) => pnr('compact', p).mhz_median), label: false }],
      refs: [{ y: PAPER_F8, cls: 'cg', label: `the paper, XC7A25T, Vivado: ${PAPER_F8} MHz`, short: `paper ${PAPER_F8}` },
             { y: pnr('fig5').mhz_median, cls: 'cg', side: 'r', label: `as drawn in Fig. 5: ${fx(pnr('fig5').mhz_median, 0)} MHz`, short: `Fig. 5: ${fx(pnr('fig5').mhz_median, 0)}` }],
      tipRows: (i) => { const r = pnr('compact', D[i]); return [{ name: 'median', cls: 'c1', value: `${fx(r.mhz_median, 0)} MHz` }, { name: 'range', cls: 'cg', value: `${fx(r.mhz_min, 0)} … ${fx(r.mhz_max, 0)}` }, { name: 'flip-flops', cls: 'cg', value: syn('compact', 8, 'paper', D[i]).ff }]; } })),
    table: { head: ['PIPE', 'Latency (clocks)', 'Median (MHz)', 'Range (MHz)', 'LUT', 'FF'], num: [0, 1, 2, 4, 5],
      rows: D.map((p) => { const r = pnr('compact', p), a = syn('compact', 8, 'paper', p); return [p, 19 + p, fx(r.mhz_median, 0), `${fx(r.mhz_min, 0)} … ${fx(r.mhz_max, 0)}`, a.lut, a.ff]; }) },
    note: 'PIPE adds register levels between the adders of the folded rotation unit; every level costs one clock of latency and no LUT.' });
  const AN = { fig5: 'as drawn in Fig. 5', compact: 'compact', 'even-odd': 'even–odd, four multipliers' };
  const asic = card({ title: 'Standard cells', sub: `${X.asic_library}; Yosys and OpenSTA, before placement; energy at ${fx(X.asic_clock_mhz, 0)} MHz from a gate-level simulation`, fig: null,
    extra: tableEl({ head: ['Design', 'W', 'Constants', 'PIPE', 'Area (GE)', 'FF', 'pJ per sample, photograph', 'random', 'Fastest netlist (MHz)'], num: [1, 3, 4, 5, 6, 7, 8],
      rows: X.asic.map((r) => ({ cells: [AN[r.design], r.w, r.mode ? MODE_NAME[r.mode] : '–', r.pipe, int(r.gate_equivalents), r.flip_flops, fx(r.pj_photo, 1), fx(r.pj_random, 1), fx(r.mhz_fast, 0)], hl: r.design === 'compact' })) }),
    note: 'GE: area of a two-input NAND gate. The even–odd design is a conventional DCT with four general multipliers and the same interface (experiments/baseline).' });
  host.append(h('div', { class: 'grid2' }, lutCard, clkCard),
    card({ title: `8-point DCT, WL = ${EV.paper.wl_tables_3_4}: Table 3 of the paper and this repository`, sub: `${EV.paper.device} (quoted, ${EV.paper.tool}); bracketed rows are the paper's references; rows of this repository: Yosys and nextpnr on the XC7A50T-1`, fig: null, extra: tab('table3', 8) }),
    asic,
    card({ title: '16-point DCT', sub: 'Table 4 of the paper (quoted)', fig: null, extra: tab('table4', 16),
      note: FPGA ? `The Vivado row of the 8-point table is read from the reports of this repository's RTL (${FPGA.config}).`
        : 'Pending: the figures of Vivado, which the paper uses. scripts/vivado_synth.tcl runs synthesis, place and route, writes the utilisation, timing and power reports and a file fpga_measured.json; copying that file to artifact/data/ and rebuilding turns the red cells into measured values. The RTL takes one sample per clock, so its throughput in Msps equals its clock in MHz.' }));
}

/* ---- evaluation --------------------------------------------------------------------------- */
function renderEvaluation() {
  const host = $('evaluation-body');
  const st = X.stress, ex = X.exhaustive, ph = X.photos;
  const share = (r, k) => `${fx(100 * r[k] / r.faults, 1)}\u00a0%`;
  host.append(card({ title: 'Verification of the RTL', sub: 'beyond the vector sets', fig: null,
    extra: tableEl({ head: ['Test', 'Size', 'Result'], rows: [
      ['Exactness of the folded rotation unit (rational arithmetic)', '8 outputs, both constant sets', Object.values(CA.proof).every((m) => m.every((r) => r.equal)) ? status('pass', 'all coefficients equal') : status('fail', 'differs')],
      [`Every operand pair, both rotation units, W = ${ex.widths.join(', ')}`, `${int(ex.outputs)} outputs`, status(ex.mismatches ? 'fail' : 'pass', `${ex.mismatches} mismatches`)],
      ['Random frames, pauses and resets, both architectures side by side', `${int(st.clocks)} clocks, ${int(st.resets)} resets, ${int(st.words_compared)} words`, status(st.word_mismatches + st.valid_mismatches ? 'fail' : 'pass', `${st.word_mismatches + st.valid_mismatches} errors`)],
      [`${ph.pictures} whole pictures through the 2-D processor, three configurations`, `${int(ph.coefficients)} coefficients`, status(ph.wrong ? 'fail' : 'pass', `${ph.wrong} wrong`)],
      ...X.faults.map((r) => [`Stuck-at faults, ${r.arch === 'compact' ? 'compact' : 'Fig. 5'}, W = ${r.w}, ${MODE_NAME[r.mode]}${r.pipe ? `, PIPE = ${r.pipe}` : ''}`, `${int(r.faults)} faults`, `self-test finds ${share(r, 'found_by_selftest')}, the vector set ${share(r, 'found_by_vectors')}`]),
    ] }) }));
  const bs = (n) => {
    const T = n === 8 ? 6 : 7, r = (m, w) => xrow(X.bsd100, { n, mode: m, w });
    return card({ title: `BSD-100, ${n} × ${n} blocks`, sub: `mean SSIM over the 100 pictures; Table ${T} of the paper on the same data set (quoted)`,
      legend: [legendKey('1', 'this repository, paper\'s constants'), legendKey('g', `paper, Table ${T} (quoted)`, '', true)],
      fig: figure(lineChart({ xs: WSI, xTitle: 'W', yTitle: 'SSIM', y: { min: 0.5, max: 1, fmt: (v) => fx(v, 1) }, height: 280, rightPad: 16,
        series: [{ name: 'this repository', cls: 'c1', values: WSI.map((w) => r('paper', w).ssim_mean), label: false },
                 { name: `Table ${T} (paper)`, cls: 'cg', dash: true, values: WSI.map((w) => r('paper', w).paper_ssim), label: false }], valFmt: (v) => fx(v, 4) })),
      table: { head: ['W', 'Paper (quoted)', 'Paper\'s constants: SSIM', 'PSNR (dB)', 'Fine constants: SSIM', 'PSNR (dB)'], num: [0, 1, 2, 3, 4, 5],
        rows: WSI.map((w) => [w, fx(r('paper', w).paper_ssim, 3), ...MODES.flatMap((m) => [fx(r(m, w).ssim_mean, 4), r(m, w).psnr_of_mean_mse === null ? 'lossless' : fx(r(m, w).psnr_of_mean_mse, 2)])]) } });
  };
  host.append(h('div', { class: 'grid2' }, bs(8), bs(16)));
  const J = X.jpeg.rows, jr = (t) => J.find((r) => r.transform === t);
  const shown = [['double precision', 'g'], ['processor, paper, W = 12', '1'], ['RDCT', '2'], ['LO', '3']];
  const label = { 'processor, paper, W = 12': 'processor, W = 12', RDCT: 'RDCT (Cintra and Bayer)', LO: 'LO (Lengwehasatit and Ortega)' };
  const pts = shown.flatMap(([t, c]) => jr(t).bpp.map((b, i) => ({ x: b, y: jr(t).psnr[i], fill: `f${c}`, r: 4,
    tip: { head: `${label[t] || t}, quality ${X.jpeg.quality[i]}`, rows: [{ name: 'bit/pixel', cls: `c${c}`, value: fx(b, 3) }, { name: 'PSNR', cls: `c${c}`, value: `${fx(jr(t).psnr[i], 2)} dB` }] } })));
  const bd = (r) => (r.transform === 'double precision' ? 'reference' : r.bd_rate_percent === null ? 'no overlap' : `${sign(r.bd_rate_percent, 2)} %`);
  const xmax = Math.ceil(Math.max(...pts.map((q) => q.x)) * 2) / 2;
  host.append(card({ title: 'JPEG with the processor as its DCT', sub: '24 Kodak pictures (luma), ten quality factors, standard files read by a standard decoder; averages',
    legend: shown.map(([t, c]) => legendKey(c, label[t] || t)),
    fig: figure(scatter({ x: { min: 0, max: xmax, fmt: (v) => fx(v, 1) }, y: { min: 26, max: 44, fmt: String }, xTitle: 'bit per pixel', yTitle: 'PSNR (dB)', height: 340,
      lines: shown.map(([t, c]) => ({ cls: `c${c}`, pts: jr(t).bpp.map((b, i) => [b, jr(t).psnr[i]]) })), points: pts })),
    table: { head: ['Forward DCT', 'Bit rate at equal PSNR', 'PSNR at equal bit rate (dB)', 'Coding gain (dB)'], num: [1, 2, 3],
      rows: J.map((r) => { const k = { 'double precision': 'DCT', HEVC: 'HEVC', LO: 'LO', RDCT: 'RDCT', 'BAS-2008': 'BAS-2008', SDCT: 'SDCT' }[r.transform] || (r.transform.includes('fine') ? 'processor, fine' : 'processor, paper');
        return [r.transform, bd(r), r.transform === 'double precision' ? '' : sign(r.bd_psnr_db, 3), fx(X.transforms.find((t) => t.transform === k).cg, 3)]; }) },
    note: `Bjøntegaard differences against the double-precision DCT: ${bd(jr('processor, paper, W = 12'))} for the 12-bit processor with the paper's constants, ${bd(jr('HEVC'))} for the core transform of HEVC, ${bd(jr('RDCT'))} for the rounded DCT. The table view lists every variant.` }));
  const E = X.ecg, steps = [2, 4, 8, 16, 32], names = [...new Set(E.rows.map((r) => r.dct))];
  host.append(card({ title: 'A sensor signal: five minutes of ECG', sub: `MIT-BIH record 208, 360 Hz, 8 bits, ${int(E.samples)} samples, ${E.beats} beats; compression / error (PRDN) / beats found in the decoded signal`, fig: null,
    extra: tableEl({ head: ['Quantiser step', ...names.map((n) => n.replace('paper, ', ''))], num: [0], rows: steps.map((s) => [s, ...names.map((n) => { const r = xrow(E.rows, { dct: n, step: s }); return `${fx(r.compression, 1)} : 1 / ${fx(r.prdn_percent, 1)} % / ${r.beats_found}`; })]) }),
    note: 'The 1-D processor codes frames of eight samples. At W = 12 the rate stays within 1 % and the error within 0.05 points of the double-precision DCT, and the same beats are found.' }));
}

/* ---- reproduce --------------------------------------------------------------------------- */
function renderReproduce() {
  const host = $('reproduce-body');
  const cmds = [
    ['bash scripts/smoke_test.sh quick', 'a few seconds: models, RTL, stream wrapper, self-test, two demos'],
    ['bash scripts/smoke_test.sh', 'everything the installed tools can run: unit tests, generated files, vectors, RTL, HLS, demos, short experiments'],
    ['pip install -e "python[test,figures]"', 'install the package with the test and figure dependencies'],
    ['pytest -q python/tests', 'unit tests: rounding, flow graphs, rotation units, ranges, cycle models, generated files up to date'],
    ['python3 scripts/run_rtl.py', 'every streamed vector set through the Verilog test benches (Icarus Verilog), both architectures, every pipeline depth, the on-chip self-test'],
    ['python3 demo/run_all.py', 'eight self-checking demos: one frame clock by clock, photograph, JPEG files, RTL to JPEG, word length, ECG, video, self-test'],
    ['python3 experiments/run_all.py --quick', 'short versions of the experiments behind the evaluation (synthesis, stress runs, fault coverage, data sets); without --quick they rewrite the stored results'],
    ['python3 scripts/run_hls_csim.py', 'the HLS kernels in C simulation against the same vectors'],
    ['octave --eval "addpath(\'matlab\'); run_tests"', 'the MATLAB model against the same vectors (MATLAB or Octave)'],
    ['python3 scripts/make_figures.py', 'the figures of the README, from the models'],
    ['python3 scripts/make_artifact.py --check', 'recompute every number of this page and compare with the committed data and page'],
    ['node artifact/tests/selfcheck.js', 'the page model and SHA-256 against the vectors, without a browser'],
    ['vivado -mode batch -source scripts/vivado_synth.tcl', 'FPGA resources, timing and power (needs Vivado)'],
  ];
  const digestRows = [], live = [];
  for (const n of VSETS) {
    for (const [suf, f] of Object.entries(EV.vectors.sets[n].files)) {
      const st = h('span', { class: 'st run' }, '…');
      live.push([st, n, suf]);
      digestRows.push([code(`${n}_${suf}`), int(f.bytes), h('span', { class: 'mono small', text: f.sha256 }), st]);
    }
  }
  const env = EV.meta.environment;
  host.append(
    card({ title: 'Commands', sub: 'from the repository root', fig: null, extra: tableEl({ head: ['Command', 'What it does'], rows: cmds.map(([c, d]) => [h('span', { class: 'cmd-row' }, code(c)), d]) }) }),
    card({ title: 'This build', fig: null,
      extra: h('dl', { class: 'kv' },
        h('dt', { text: 'Source digest' }), h('dd', {}, h('span', { class: 'mono', text: EV.meta.source.sha256 }), ` (${EV.meta.source.n_files} files: python/pdct/*.py and vectors/*)`),
        h('dt', { text: 'Computed with' }), h('dd', { text: `Python ${env.python}, NumPy ${env.numpy}${env['scikit-image'] ? ', scikit-image ' + env['scikit-image'] : ''}` }),
        h('dt', { text: 'Photographs' }), h('dd', { text: PH.images.map((i) => `${nice(i.name)} ${i.shape[1]}×${i.shape[0]}`).join(', ') })),
      note: 'The digest changes with any edit of the model sources or the vectors, so a page built from other sources can be told apart. python3 scripts/make_artifact.py --check fails when evidence.json or index.html no longer match.' }),
    card({ title: 'Vector files', sub: 'SHA-256 of the files embedded in this page, recomputed in the browser and compared with the digest recorded at build time', fig: null,
      extra: h('details', {}, h('summary', { text: `${digestRows.length} files` }), tableEl({ head: ['File', 'Bytes', 'SHA-256', 'Match'], num: [1], rows: digestRows })) }));
  return () => {
    for (const [st, n, suf] of live) {
      const ok = LIVE.sets[n].digests[suf] === EV.vectors.sets[n].files[suf].sha256;
      st.replaceChildren(icon(ok ? 'check' : 'cross'), ok ? 'match' : 'differs');
      st.className = `st ${ok ? 'pass' : 'fail'}`;
    }
  };
}

/* ---- theme and start --------------------------------------------------------------------- */
function setupTheme() {
  const btn = $('theme'), order = ['auto', 'light', 'dark'];
  let cur = 'auto';
  try { cur = localStorage.getItem('pdct-theme') || 'auto'; } catch (e) { /* storage unavailable */ }
  const apply = () => {
    if (cur === 'auto') document.documentElement.removeAttribute('data-theme'); else document.documentElement.dataset.theme = cur;
    btn.textContent = `Theme: ${cur}`;
  };
  btn.addEventListener('click', () => {
    cur = order[(order.indexOf(cur) + 1) % order.length];
    try { localStorage.setItem('pdct-theme', cur); } catch (e) { /* storage unavailable */ }
    apply();
  });
  apply();
}

async function init() {
  setupTheme();
  const heroUpdate = renderHero();
  renderClock();
  const paintClaims = renderClaims();
  const verify = renderVerify();
  renderAccuracy();
  renderPhotos();
  renderPipeline();
  const constUpdate = renderConstants();
  renderHardware();
  renderEvaluation();
  const reproUpdate = renderReproduce();
  $('foot').append(`Built from source digest ${EV.meta.source.sha256.slice(0, 12)} · `,
    h('a', { href: EV.meta.repository, rel: 'noopener' }, EV.meta.repository.replace('https://', '')), ' · ',
    h('a', { href: `https://doi.org/${EV.meta.citation.doi}`, rel: 'noopener' }, `doi:${EV.meta.citation.doi}`));
  const run = async () => {
    verify.prog.textContent = 'running …';
    await runLive((s) => { verify.prog.textContent = `${s} …`; });
    heroUpdate(); paintClaims(); verify.fill(); constUpdate(); reproUpdate();
  };
  verify.btn.addEventListener('click', run);
  await run();
}
init().catch((e) => {
  document.body.dataset.live = 'fail';
  document.body.prepend(h('pre', { class: 'pending-ink', style: 'padding:12px;white-space:pre-wrap', text: `Page error: ${e && e.stack || e}` }));
  throw e;
});
})();
