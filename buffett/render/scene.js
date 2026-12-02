'use strict';
/* 雪球 · 巴菲特的一生 — deterministic canvas renderer.
   renderFrame(i) draws frame i of build/timeline.json. Every pixel is a pure function of the
   frame index, so frames can be rendered in parallel workers. */

const W = 1920, H = 1080;
const cv = document.getElementById('c');
const ctx = cv.getContext('2d');
const CLEAN = /clean=1/.test(location.search);

let TL, F, EV, FPS, PXY, Y0, Y1, E, IN;
const BALL_SX = 640, LANE_SY = 838, SLOPE = 0.085;
const GOLD = [236, 196, 120], GOLD2 = [255, 222, 160], WHITE = [255, 255, 255];

// ---------------------------------------------------------------- helpers
const clamp = (x, a, b) => (x < a ? a : x > b ? b : x);
const lerp = (a, b, t) => a + (b - a) * t;
const smooth = (e0, e1, x) => { const u = clamp((x - e0) / (e1 - e0), 0, 1); return u * u * (3 - 2 * u); };
const win = (t, a, b, fi, fo) => smooth(a, a + fi, t) * (1 - smooth(b - fo, b, t));
const easeOutCubic = u => 1 - Math.pow(1 - clamp(u, 0, 1), 3);
const easeInOutCubic = u => { u = clamp(u, 0, 1); return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2; };
const easeOutBack = (u, s = 1.7) => { u = clamp(u, 0, 1); const c3 = s + 1; return 1 + c3 * Math.pow(u - 1, 3) + s * Math.pow(u - 1, 2); };
const hex = h => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
const mixc = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
const rgba = (c, a = 1) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${clamp(a, 0, 1).toFixed(4)})`;
function hash(n) { const x = Math.sin(n * 12.9898 + 78.233) * 43758.5453; return x - Math.floor(x); }
const h2 = (a, b) => hash(a * 157.31 + b * 31.7 + 0.5);

// ---------------------------------------------------------------- world
const gnd = wx => SLOPE * wx + 16 * Math.sin(wx / 640) + 9 * Math.sin(wx / 233 + 1.3);
const crest = wx => gnd(wx) - 150 + 22 * Math.sin(wx / 530 + 0.7) + 10 * Math.sin(wx / 170 + 2);
const yearX = y => (y - 1930) * PXY;
const xYear = x => x / PXY + 1930;

// sky palette over a lifetime: u = 0 (birth, pre-dawn) .. 1 (death, night)
const PAL = [
  [0.00, '#060b1e', '#16224a', '#3d3f6e', '#ff9a7a', '#7d8bb6', '#26315c', 1.0],
  [0.09, '#1b2d5e', '#4f5f94', '#f2a27c', '#ffb48c', '#f1dedd', '#8a93c2', 0.35],
  [0.20, '#3a6fb6', '#89b4e0', '#f3e7d8', '#fff0d2', '#ffffff', '#a8bee0', 0.0],
  [0.50, '#2e6dc2', '#7eb2e8', '#dcefff', '#ffffff', '#ffffff', '#afc6e8', 0.0],
  [0.72, '#3a69ae', '#90b0d8', '#f4e2c2', '#fff0c8', '#fffaf0', '#adbbda', 0.0],
  [0.85, '#4a5896', '#c08c8c', '#ffb070', '#ffc080', '#ffe6cc', '#9a98c6', 0.0],
  [0.935, '#2a2f62', '#8a5a78', '#ff8a55', '#ff9050', '#f6cdb8', '#6c6ca8', 0.12],
  [0.975, '#141a40', '#3a3466', '#a05a6a', '#c06070', '#a8a8cc', '#3c4478', 0.55],
  [1.00, '#04070f', '#0d1430', '#222d55', '#405080', '#7b89b4', '#1f2952', 1.0],
].map(k => [k[0], hex(k[1]), hex(k[2]), hex(k[3]), hex(k[4]), hex(k[5]), hex(k[6]), k[7]]);
function palAt(u) {
  u = clamp(u, 0, 1);
  let k = 0; while (k < PAL.length - 2 && u > PAL[k + 1][0]) k++;
  const a = PAL[k], b = PAL[k + 1], t = smooth(a[0], b[0], u);
  return { top: mixc(a[1], b[1], t), mid: mixc(a[2], b[2], t), hor: mixc(a[3], b[3], t), glow: mixc(a[4], b[4], t),
           lit: mixc(a[5], b[5], t), shade: mixc(a[6], b[6], t), stars: lerp(a[7], b[7], t), u };
}

// ---------------------------------------------------------------- text helpers
function font(f, px) { ctx.font = `${px}px ${f}`; }
function parseHL(s) {
  const out = []; let hl = false, buf = '';
  for (const ch of s) {
    if (ch === '{' || ch === '}') { if (buf) out.push({ s: buf, hl }); buf = ''; hl = ch === '{'; continue; }
    buf += ch;
  }
  if (buf) out.push({ s: buf, hl });
  return out;
}
const NO_START = '，。、；：？！）」』》…—,.;:?!)%';
// words that should not be split across lines
const GLUE = ['奥马哈', '伯克希尔·哈撒韦', '伯克希尔', '格雷厄姆', '查理·芒格', '芒格', '可口可乐', '喜诗糖果', '盖茨基金会',
  '格雷格·阿贝尔', '霍华德', '《巴伦周刊》', '《聪明的投资者》', '《福布斯》', '卡耐基', '苏珊', '哥伦比亚', '内布拉斯加州',
  '股票经纪人', '美分', '万美元', '亿美元', '美元', '房子', '邻居', '纺织厂', '结业证书', '办公室', '公司', '股东大会', '首富',
  '标普 500', '慈善', '投资', '捐赠', '年化', '最蠢', '持仓', '起立', '辞世', '享年 96 岁', '12 月 1 日', '8 月 30 日'];
function tokens(segs) {
  const out = [];
  for (const g of segs) {
    let s = g.s, i = 0;
    while (i < s.length) {
      const w = GLUE.find(w => s.startsWith(w, i));
      if (w) { out.push({ s: w, hl: g.hl }); i += w.length; continue; }
      const m = /^[0-9][0-9.,]*(\s?(万美元|亿美元|美元|美分|岁|年|月|日|天|股|英亩))?|^[A-Za-z0-9.,%$\/'’\-]+|^\n|^\s+|^./u.exec(s.slice(i));
      out.push({ s: m[0], hl: g.hl }); i += m[0].length;
    }
  }
  return out;
}
function wrap(text, maxW) {           // -> lines of runs [{s, hl}]
  const toks = tokens(parseHL(text));
  const lines = [[]]; let w = 0;
  for (const tk of toks) {
    if (tk.s === '\n') { lines.push([]); w = 0; continue; }
    const tw = ctx.measureText(tk.s).width;
    const isSpace = /^\s+$/.test(tk.s);
    if (w + tw > maxW && w > 0 && !NO_START.includes(tk.s[0])) {
      if (isSpace) continue;
      lines.push([]); w = 0;
    }
    if (isSpace && w === 0) continue;
    lines[lines.length - 1].push(tk); w += tw;
  }
  return lines.map(l => {                // merge runs with the same highlight
    const r = [];
    for (const tk of l) { if (r.length && r[r.length - 1].hl === tk.hl) r[r.length - 1].s += tk.s; else r.push({ s: tk.s, hl: tk.hl }); }
    return r;
  });
}
function wrapBalanced(text, maxW) {
  const base = wrap(text, maxW);
  if (base.length < 2) return base;
  const lastW = base[base.length - 1].reduce((s, r) => s + ctx.measureText(r.s).width, 0);
  if (lastW > maxW * 0.3) return base;
  if (base.length === 2) {          // two lines: break after the punctuation closest to the middle
    const toks = tokens(parseHL(text));
    const ws = toks.map(t => ctx.measureText(t.s).width), tot = ws.reduce((s, w) => s + w, 0);
    let best = -1, bd = 1e9, cum = 0;
    for (let k = 0; k < toks.length - 1; k++) {
      cum += ws[k];
      if (/[，。；：！？]$/.test(toks[k].s) && cum <= maxW && tot - cum <= maxW && Math.abs(cum - tot / 2) < bd) { bd = Math.abs(cum - tot / 2); best = k; }
    }
    if (best >= 0 && bd < tot * 0.3) {
      const merge = l => { const r = []; for (const tk of l) { if (r.length && r[r.length - 1].hl === tk.hl) r[r.length - 1].s += tk.s; else r.push({ s: tk.s, hl: tk.hl }); } return r; };
      const l2 = toks.slice(best + 1); while (l2.length && /^\s+$/.test(l2[0].s)) l2.shift();
      return [merge(toks.slice(0, best + 1)), merge(l2)];
    }
  }
  let lo = maxW * 0.5, hi = maxW;
  for (let k = 0; k < 14; k++) { const mid = (lo + hi) / 2; if (wrap(text, mid).length > base.length) lo = mid; else hi = mid; }
  return wrap(text, hi + 1);
}
function drawRuns(runs, x, y, col, hlCol, a, align = 'left') {
  let w = 0; for (const r of runs) w += ctx.measureText(r.s).width;
  let cx = align === 'center' ? x - w / 2 : x;
  ctx.textAlign = 'left';
  for (const r of runs) { ctx.fillStyle = rgba(r.hl ? hlCol : col, a); ctx.fillText(r.s, cx, y); cx += ctx.measureText(r.s).width; }
  return w;
}
function textC(s, x, y, f, px, col, a, spacing = 0) {
  font(f, px); ctx.letterSpacing = spacing + 'px'; ctx.textAlign = 'center';
  ctx.fillStyle = rgba(col, a); ctx.fillText(s, x + spacing / 2, y); ctx.letterSpacing = '0px';
}
function roundRect(x, y, w, h, r) {
  ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
}

// ---------------------------------------------------------------- state per frame
function frameState(i) {
  const t = i / FPS;
  const y = F.y[i], r = F.r[i];
  const wx = yearX(y);
  const camX = wx - BALL_SX;
  const camY = SLOPE * wx - LANE_SY;
  const panU = E ? easeInOutCubic((t - E.pan) / 2.8) : 0;
  const u = (y - Y0) / (Y1 - Y0);
  return { i, t, y, r, wx, camX, camY, rot: F.rot[i], spd: F.spd[i], nw: F.nw[i], pan: panU * 820, pal: palAt(u), u };
}
const SX = (S, wx, par = 1) => wx - S.camX * par;
const SY = (S, wy, par = 1) => wy - S.camY + S.pan * par;

// weather: base snowfall, storms around flagged events, none after the stop
function weather(S) {
  let snow = 0.45 + 0.25 * smooth(1945, 1960, S.y), wind = 0.0;
  for (const e of EV) {
    if (!e.storm) continue;
    const k = win(S.t, e.tIn - 1.2, e.tOut + 1.2, 1.2, 1.5);
    snow += 1.1 * k; wind += k;
  }
  snow *= 1 - smooth(E.stop - 0.5, E.stop + TL.bar, S.t);
  if (S.t < TL.tIntro) snow *= smooth(IN.titleOut, TL.tIntro, S.t) * 0.6;
  return { snow, wind };
}

// ---------------------------------------------------------------- layers
function drawSky(S) {
  const P = S.pal, sh = S.pan * 0.55;
  const g = ctx.createLinearGradient(0, -200 + sh * 0.3, 0, 760 + sh);
  g.addColorStop(0, rgba(P.top)); g.addColorStop(0.55, rgba(P.mid)); g.addColorStop(1, rgba(P.hor));
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  // stars
  const sa = Math.max(P.stars, 0);
  if (sa > 0.01) {
    for (let k = 0; k < 340; k++) {
      const x = hash(k * 3.1) * W, yy = Math.pow(hash(k * 7.7 + 1), 1.35) * 820 + S.pan * 0.12 - 40;
      const tw = 0.55 + 0.45 * Math.sin(S.t * (1.2 + hash(k) * 2.5) + k);
      const b = hash(k * 1.3 + 9);
      const a = sa * tw * (0.25 + 0.75 * b) * (1 - smooth(560, 900, yy - S.pan * 0.5));
      if (a < 0.02) continue;
      const s = 0.8 + 1.8 * b * b;
      ctx.fillStyle = rgba(mixc([200, 215, 255], WHITE, b), a);
      ctx.fillRect(x - s / 2, yy - s / 2, s, s);
      if (b > 0.93) { ctx.fillStyle = rgba([200, 220, 255], a * 0.35); ctx.fillRect(x - 4, yy - 0.5, 8, 1); ctx.fillRect(x - 0.5, yy - 4, 1, 8); }
    }
  }
  // sun
  const su = (S.u - 0.075) / 0.875;
  if (su > -0.05 && su < 1.05 && S.t > TL.tIntro - 2) {
    const sx = lerp(0.05 * W, 0.95 * W, su), sy = 720 - Math.sin(Math.PI * clamp(su, 0, 1)) * 560 + S.pan * 0.5;
    const low = 1 - Math.sin(Math.PI * clamp(su, 0, 1));
    const gc = mixc(P.glow, [255, 150, 90], low * 0.6);
    let gg = ctx.createRadialGradient(sx, sy, 0, sx, sy, 520);
    gg.addColorStop(0, rgba(gc, 0.55)); gg.addColorStop(0.25, rgba(gc, 0.18)); gg.addColorStop(1, rgba(gc, 0));
    ctx.fillStyle = gg; ctx.fillRect(0, 0, W, H);
    gg = ctx.createRadialGradient(sx, sy, 0, sx, sy, 60);
    gg.addColorStop(0, rgba(mixc([255, 252, 240], gc, low * 0.5), 1)); gg.addColorStop(0.7, rgba(mixc([255, 245, 225], gc, low * 0.7), 0.95));
    gg.addColorStop(1, rgba(gc, 0));
    ctx.fillStyle = gg; ctx.beginPath(); ctx.arc(sx, sy, 60, 0, Math.PI * 2); ctx.fill();
    S.sun = { x: sx, y: sy, low };
  } else S.sun = null;
  // clouds (daylight)
  const day = 1 - Math.max(P.stars, 0);
  if (day > 0.05) {
    for (let k = 0; k < 7; k++) {
      const par = 0.04 + 0.03 * hash(k + 40);
      let cx = (hash(k + 11) * 2600 - S.camX * par - S.t * 6 * (0.5 + hash(k))) % 2600; if (cx < -400) cx += 2600;
      const cy = 120 + hash(k + 21) * 300 + S.pan * 0.4;
      const cw = 260 + hash(k + 31) * 260;
      for (let j = 0; j < 5; j++) {
        const ox = (j - 2) * cw * 0.22, oy = Math.sin(j * 1.7 + k) * 14, rr = cw * (0.22 + 0.08 * Math.sin(j * 2.3 + k));
        const gg = ctx.createRadialGradient(cx + ox, cy + oy, 0, cx + ox, cy + oy, rr);
        const cc = mixc(WHITE, P.glow, 0.35);
        gg.addColorStop(0, rgba(cc, 0.16 * day)); gg.addColorStop(1, rgba(cc, 0));
        ctx.fillStyle = gg; ctx.fillRect(cx + ox - rr, cy + oy - rr, rr * 2, rr * 2);
      }
    }
  }
}

function ridge(x, spacing, hmin, hmax, seed) {
  const i0 = Math.floor(x / spacing);
  let best = -1e9;
  for (let i = i0 - 3; i <= i0 + 3; i++) {
    const p = (i + hash(i * 1.7 + seed)) * spacing;
    const h = hmin + (hmax - hmin) * hash(i * 3.3 + seed + 5);
    const s = 0.55 + 0.5 * hash(i * 5.1 + seed);
    const v = h - Math.abs(x - p) * s + 6 * Math.sin(x / 37 + i);
    if (v > best) best = v;
  }
  return best;
}
function drawMountains(S) {
  const P = S.pal;
  const layers = [
    { par: 0.035, base: 690, spacing: 520, hmin: 140, hmax: 360, seed: 1, col: mixc(mixc(P.hor, P.top, 0.45), WHITE, 0.15), snow: 0.55, pan: 0.42 },
    { par: 0.09, base: 735, spacing: 380, hmin: 90, hmax: 230, seed: 7, col: mixc(mixc(P.shade, P.top, 0.35), P.hor, 0.2), snow: 0.45, pan: 0.55 },
  ];
  for (const L of layers) {
    const base = L.base + S.pan * L.pan;
    ctx.beginPath(); ctx.moveTo(-10, H + 10);
    let top = 1e9;
    for (let sx = -10; sx <= W + 10; sx += 8) {
      const yy = base - Math.max(0, ridge(sx + S.camX * L.par, L.spacing, L.hmin, L.hmax, L.seed));
      top = Math.min(top, yy); ctx.lineTo(sx, yy);
    }
    ctx.lineTo(W + 10, H + 10); ctx.closePath();
    const g = ctx.createLinearGradient(0, base - L.hmax, 0, base + 40);
    g.addColorStop(0, rgba(mixc(L.col, P.lit, L.snow))); g.addColorStop(0.35, rgba(mixc(L.col, P.lit, L.snow * 0.45)));
    g.addColorStop(1, rgba(mixc(L.col, P.hor, 0.35)));
    ctx.fillStyle = g; ctx.fill();
  }
  // distant forest band
  const base = 780 + S.pan * 0.7, par = 0.3;
  ctx.beginPath(); ctx.moveTo(-10, H + 10);
  for (let sx = -10; sx <= W + 10; sx += 6) {
    const wx = sx + S.camX * par;
    const k = Math.floor(wx / 14);
    const th = 18 + 30 * hash(k * 1.3) * (0.6 + 0.4 * Math.sin(wx / 300));
    const frac = (wx / 14) - k;
    const yy = base - 10 * Math.sin(wx / 410) - th * (1 - Math.abs(frac - 0.5) * 2);
    ctx.lineTo(sx, yy);
  }
  ctx.lineTo(W + 10, H + 10); ctx.closePath();
  ctx.fillStyle = rgba(mixc(mixc([30, 58, 66], P.top, 0.45), P.hor, 0.25), 0.9); ctx.fill();
}

function pine(x, y, h, col, snowCol, seed) {
  const w = h * 0.42;
  ctx.fillStyle = rgba(mixc(col, [40, 25, 15], 0.5)); ctx.fillRect(x - h * 0.03, y - h * 0.12, h * 0.06, h * 0.14);
  const tiers = 4;
  for (let k = 0; k < tiers; k++) {
    const ty = y - h * 0.1 - k * h * 0.21, tw = w * (1 - k * 0.2), th = h * 0.36;
    ctx.fillStyle = rgba(col);
    ctx.beginPath(); ctx.moveTo(x - tw, ty); ctx.lineTo(x, ty - th); ctx.lineTo(x + tw, ty); ctx.closePath(); ctx.fill();
    ctx.fillStyle = rgba(snowCol, 0.92);
    ctx.beginPath(); ctx.moveTo(x - tw * 0.55, ty - th * 0.45); ctx.lineTo(x, ty - th); ctx.lineTo(x + tw * 0.55, ty - th * 0.45);
    ctx.quadraticCurveTo(x + tw * 0.2, ty - th * 0.38 + 3 * hash(seed + k), x, ty - th * 0.5);
    ctx.quadraticCurveTo(x - tw * 0.2, ty - th * 0.36, x - tw * 0.55, ty - th * 0.45); ctx.fill();
  }
}

function drawGround(S) {
  const P = S.pal;
  // snow field from the crest down to the bottom of the screen
  ctx.beginPath(); ctx.moveTo(-10, H + 10);
  for (let sx = -10; sx <= W + 10; sx += 8) ctx.lineTo(sx, SY(S, crest(sx + S.camX)));
  ctx.lineTo(W + 10, H + 10); ctx.closePath();
  const cy = SY(S, crest(S.wx));
  const g = ctx.createLinearGradient(0, cy - 40, 0, H + 80 + S.pan);
  g.addColorStop(0, rgba(mixc(P.lit, P.hor, 0.25))); g.addColorStop(0.3, rgba(P.lit));
  g.addColorStop(0.7, rgba(mixc(P.lit, P.shade, 0.35))); g.addColorStop(1, rgba(mixc(P.lit, P.shade, 0.7)));
  ctx.fillStyle = g; ctx.fill();
  // crest rim light
  ctx.beginPath();
  for (let sx = -10; sx <= W + 10; sx += 8) { const yy = SY(S, crest(sx + S.camX)); sx < -5 ? ctx.moveTo(sx, yy) : ctx.lineTo(sx, yy); }
  ctx.strokeStyle = rgba(mixc(WHITE, P.glow, 0.4), 0.55); ctx.lineWidth = 2.5; ctx.stroke();
  // soft drifts (shading bands across the slope)
  for (let k = 0; k < 3; k++) {
    ctx.beginPath();
    for (let sx = -10; sx <= W + 10; sx += 10) {
      const wx = sx + S.camX;
      const yy = SY(S, gnd(wx) + 40 + k * 70 + 18 * Math.sin(wx / (300 + k * 90) + k * 2));
      sx < -5 ? ctx.moveTo(sx, yy) : ctx.lineTo(sx, yy);
    }
    ctx.strokeStyle = rgba(P.shade, 0.10 + 0.04 * k); ctx.lineWidth = 16 + k * 10; ctx.stroke();
  }
  // crest trees
  const snowCol = mixc(P.lit, WHITE, 0.3);
  const tcol = mixc(mixc([26, 54, 58], P.top, 0.25), P.hor, 0.12);
  const k0 = Math.floor((S.camX - 300) / 170), k1 = Math.floor((S.camX + W + 300) / 170);
  const houseX = yearX(1958.17) + 150;
  for (let k = k0; k <= k1; k++) {
    if (hash(k * 2.7) < 0.42) continue;
    const wx = (k + hash(k * 1.9)) * 170;
    if (Math.abs(wx - houseX) < 170) continue;
    const h = 70 + 110 * hash(k * 4.1);
    pine(SX(S, wx), SY(S, crest(wx)) + 6, h, tcol, snowCol, k);
    if (hash(k * 6.3) > 0.6) pine(SX(S, wx + 46), SY(S, crest(wx + 46)) + 8, h * 0.62, tcol, snowCol, k + 9);
  }
  // the house on Farnam Street (1958)
  const hx = SX(S, houseX);
  if (hx > -200 && hx < W + 200) drawHouse(S, hx, SY(S, crest(houseX)) + 8);
}

function drawHouse(S, x, y) {
  const P = S.pal;
  const wall = mixc(mixc([150, 118, 96], P.shade, 0.45), P.top, 0.15), roof = mixc([70, 52, 50], P.top, 0.3);
  ctx.fillStyle = rgba(wall); ctx.fillRect(x - 62, y - 66, 124, 66);
  ctx.fillStyle = rgba(roof);
  ctx.beginPath(); ctx.moveTo(x - 78, y - 62); ctx.lineTo(x, y - 116); ctx.lineTo(x + 78, y - 62); ctx.closePath(); ctx.fill();
  ctx.fillStyle = rgba(mixc(P.lit, WHITE, 0.4));
  ctx.beginPath(); ctx.moveTo(x - 80, y - 60); ctx.lineTo(x, y - 119); ctx.lineTo(x + 80, y - 60); ctx.lineTo(x + 66, y - 60);
  ctx.lineTo(x, y - 104); ctx.lineTo(x - 66, y - 60); ctx.closePath(); ctx.fill();
  ctx.fillStyle = rgba(roof); ctx.fillRect(x + 34, y - 118, 14, 30);
  ctx.fillStyle = rgba(mixc(P.lit, WHITE, 0.4)); ctx.fillRect(x + 32, y - 121, 18, 5);
  const warm = [255, 196, 110];
  for (const wx of [x - 36, x + 22]) {
    const gg = ctx.createRadialGradient(wx + 8, y - 36, 0, wx + 8, y - 36, 70);
    gg.addColorStop(0, rgba(warm, 0.45)); gg.addColorStop(1, rgba(warm, 0));
    ctx.fillStyle = gg; ctx.fillRect(wx - 62, y - 106, 140, 140);
    ctx.fillStyle = rgba(mixc(warm, WHITE, 0.25), 0.95); ctx.fillRect(wx, y - 46, 18, 20);
  }
  ctx.fillStyle = rgba(mixc(roof, [0, 0, 0], 0.3)); ctx.fillRect(x - 8, y - 32, 16, 32);
  // smoke
  for (let k = 0; k < 6; k++) {
    const u = ((S.t * 0.22 + k / 6) % 1);
    const sx = x + 41 + Math.sin(u * 5 + k) * 10 + u * 40, sy = y - 124 - u * 120;
    ctx.fillStyle = rgba(mixc(P.lit, P.hor, 0.3), 0.22 * (1 - u)); ctx.beginPath(); ctx.arc(sx, sy, 6 + u * 16, 0, Math.PI * 2); ctx.fill();
  }
}

function drawFlags(S) {
  for (let k = 0; k < EV.length; k++) {
    const e = EV[k]; if (e.kind === 'quote') continue;
    const wx = yearX(e.y), sx = SX(S, wx);
    if (sx < -60 || sx > W + 60) continue;
    const by = SY(S, gnd(wx)) - 16;
    const act = win(S.t, e.tIn, e.tOut, 0.4, 0.5);
    const passed = S.t > e.tIn ? 1 : 0;
    ctx.strokeStyle = rgba(mixc([90, 70, 60], S.pal.shade, 0.3), 0.9); ctx.lineWidth = 3;
    ctx.beginPath(); ctx.moveTo(sx, by); ctx.lineTo(sx, by - 74); ctx.stroke();
    const flap = Math.sin(S.t * 3 + k) * 4;
    const col = passed ? GOLD : mixc(WHITE, S.pal.shade, 0.3);
    ctx.fillStyle = rgba(col, 0.95);
    ctx.beginPath(); ctx.moveTo(sx, by - 74); ctx.quadraticCurveTo(sx + 18, by - 70 + flap, sx + 36, by - 64 + flap);
    ctx.quadraticCurveTo(sx + 18, by - 58 + flap * 0.5, sx, by - 52); ctx.closePath(); ctx.fill();
    if (act > 0.01) {
      const gg = ctx.createRadialGradient(sx + 14, by - 64, 0, sx + 14, by - 64, 60);
      gg.addColorStop(0, rgba(GOLD2, 0.5 * act)); gg.addColorStop(1, rgba(GOLD2, 0));
      ctx.fillStyle = gg; ctx.fillRect(sx - 50, by - 130, 130, 130);
    }
  }
}

function drawPosts(S) {
  for (let d = 1930; d <= 2020; d += 10) {
    const wx = yearX(d) + 60, sx = SX(S, wx);
    if (sx < -80 || sx > W + 80) continue;
    const by = SY(S, gnd(wx)) + 92;
    const wood = mixc([118, 82, 58], S.pal.shade, 0.35);
    ctx.fillStyle = rgba(wood); ctx.fillRect(sx - 5, by - 66, 10, 70);
    ctx.fillStyle = rgba(mixc(wood, WHITE, 0.08)); roundRect(sx - 44, by - 96, 88, 38, 5); ctx.fill();
    ctx.fillStyle = rgba(mixc(S.pal.lit, WHITE, 0.5), 0.95); ctx.fillRect(sx - 46, by - 99, 92, 6);
    font('Barlow', 30); ctx.textAlign = 'center'; ctx.fillStyle = rgba([255, 244, 228], 0.95); ctx.fillText(String(d), sx, by - 66);
    ctx.fillStyle = rgba(mixc(S.pal.lit, WHITE, 0.5), 0.9);
    ctx.beginPath(); ctx.ellipse(sx, by + 4, 22, 6, 0, 0, Math.PI * 2); ctx.fill();
  }
}

function drawTrail(S) {
  const x0 = Math.max(-10, SX(S, yearX(Y0))), x1 = BALL_SX;
  if (x1 <= x0 || S.t < TL.tIntro) return;
  const P = S.pal, T = TL.trail;
  const top = [], bot = [];
  for (let sx = x0; sx <= x1 + 0.1; sx += 6) {
    const wx = sx + S.camX, yy = SY(S, gnd(wx));
    const ri = clamp(Math.round((xYear(wx) - T.y0) / T.dy), 0, T.r.length - 1);
    const hh = (1.5 + 0.17 * T.r[ri]) * Math.pow(clamp((x1 - sx) / (S.r * 1.6 + 10), 0, 1), 0.6);
    top.push([sx, yy - hh * 0.55]); bot.push([sx, yy + hh]);
  }
  ctx.beginPath(); ctx.moveTo(top[0][0], top[0][1]);
  for (const p of top) ctx.lineTo(p[0], p[1]);
  for (let k = bot.length - 1; k >= 0; k--) ctx.lineTo(bot[k][0], bot[k][1]);
  ctx.closePath();
  ctx.fillStyle = rgba(mixc(P.shade, P.lit, 0.25), 0.55); ctx.fill();
  ctx.beginPath(); for (let k = 0; k < bot.length; k++) k ? ctx.lineTo(bot[k][0], bot[k][1]) : ctx.moveTo(bot[k][0], bot[k][1]);
  ctx.strokeStyle = rgba(mixc(P.lit, WHITE, 0.6), 0.7); ctx.lineWidth = 2; ctx.stroke();
}

function ballAlpha(S) {
  if (S.t < TL.tIntro) return 0;
  return 1 - smooth(E.dissolve + 0.3, E.dissolve + 3.6, S.t);
}
function drawBall(S) {
  const a = ballAlpha(S); if (a <= 0) return;
  const P = S.pal;
  const born = easeOutBack((S.t - TL.tIntro) / 0.7, 2.2);
  const r = S.r * born * (1 - 0.25 * smooth(E.dissolve, E.dissolve + 3.6, S.t));
  if (r < 0.3) return;
  const cx = BALL_SX, gy = SY(S, gnd(S.wx)), cy = gy - r;
  // contact shadow
  ctx.fillStyle = rgba(mixc(P.shade, [10, 20, 50], 0.4), 0.35 * a);
  ctx.beginPath(); ctx.ellipse(cx + r * 0.15, gy + 1, r * 1.05, Math.max(2, r * 0.16), 0, 0, Math.PI * 2); ctx.fill();
  ctx.save(); ctx.globalAlpha = a;
  // lumpy outline that rotates with the ball
  ctx.beginPath();
  for (let k = 0; k <= 72; k++) {
    const ph = (k / 72) * Math.PI * 2;
    const rr = r * (1 + 0.022 * Math.sin(5 * (ph - S.rot)) + 0.014 * Math.sin(9 * (ph - S.rot) + 1.3) + 0.01 * Math.sin(14 * (ph - S.rot) + 0.4));
    const px = cx + Math.cos(ph) * rr, py = cy + Math.sin(ph) * rr;
    k ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
  }
  ctx.closePath();
  const lx = S.sun ? clamp((S.sun.x - cx) / 900, -0.6, 0.6) : -0.3;
  const g = ctx.createRadialGradient(cx + lx * r - 0.15 * r, cy - 0.42 * r, r * 0.05, cx, cy, r * 1.05);
  g.addColorStop(0, rgba(mixc(WHITE, P.glow, 0.15))); g.addColorStop(0.45, rgba(mixc(P.lit, WHITE, 0.3)));
  g.addColorStop(0.85, rgba(mixc(P.lit, P.shade, 0.55))); g.addColorStop(1, rgba(P.shade));
  ctx.fillStyle = g; ctx.fill();
  ctx.save(); ctx.clip();
  // packed-snow texture rotating with the ball: rolled-in layers and fine flecks
  ctx.lineCap = 'round';
  for (let k = 0; k < 3; k++) {
    const rho = r * (0.45 + 0.17 * k + 0.04 * hash(k * 2.9)), ph0 = hash(k * 4.3) * Math.PI * 2 + S.rot;
    ctx.strokeStyle = rgba(WHITE, 0.1); ctx.lineWidth = Math.max(1, r * 0.03);
    ctx.beginPath(); ctx.arc(cx, cy, rho, ph0, ph0 + 1.2 + 1.4 * hash(k * 7.1)); ctx.stroke();
  }
  for (let k = 0; k < 46; k++) {
    const rho = r * (0.08 + 0.86 * Math.sqrt(hash(k * 3.7))), ph = hash(k * 9.1) * Math.PI * 2 + S.rot;
    const px = cx + Math.cos(ph) * rho, py = cy + Math.sin(ph) * rho;
    const s = Math.max(0.6, r * (0.012 + 0.03 * hash(k * 1.1)));
    const dark = hash(k * 5.5) < 0.45;
    ctx.fillStyle = rgba(dark ? P.shade : WHITE, dark ? 0.16 : 0.45);
    ctx.beginPath(); ctx.ellipse(px, py, s * 1.6, s, ph, 0, Math.PI * 2); ctx.fill();
  }
  // terminator: soft shadow on the side away from the light
  {
    const lxs = S.sun ? Math.sign(S.sun.x - cx) || -1 : -1;
    const sg = ctx.createRadialGradient(cx + lxs * r * 0.55, cy - r * 0.55, r * 0.6, cx + lxs * r * 0.2, cy - r * 0.2, r * 1.6);
    sg.addColorStop(0, rgba(P.shade, 0)); sg.addColorStop(1, rgba(mixc(P.shade, [20, 30, 70], 0.3), 0.45));
    ctx.fillStyle = sg; ctx.fillRect(cx - r * 1.1, cy - r * 1.1, r * 2.2, r * 2.2);
  }
  // rim light toward the sun
  if (S.sun) {
    const ang = Math.atan2(S.sun.y - cy, S.sun.x - cx);
    ctx.strokeStyle = rgba(mixc(P.glow, WHITE, 0.3), 0.55); ctx.lineWidth = Math.max(1.5, r * 0.06);
    ctx.beginPath(); ctx.arc(cx, cy, r * 0.97, ang - 0.9, ang + 0.9); ctx.stroke();
  }
  ctx.restore();
  // final glow
  const gl = smooth(E.glow, E.dissolve + 0.6, S.t);
  if (gl > 0) {
    ctx.globalCompositeOperation = 'lighter';
    const gg = ctx.createRadialGradient(cx, cy, r * 0.2, cx, cy, r * 2.6);
    gg.addColorStop(0, rgba([255, 214, 150], 0.55 * gl)); gg.addColorStop(0.4, rgba([255, 190, 120], 0.22 * gl)); gg.addColorStop(1, rgba([255, 170, 100], 0));
    ctx.fillStyle = gg; ctx.fillRect(cx - r * 2.7, cy - r * 2.7, r * 5.4, r * 5.4);
    ctx.globalCompositeOperation = 'source-over';
  }
  ctx.restore();
  // birth sparkle
  const bs = (S.t - TL.tIntro) / 1.2;
  if (bs > 0 && bs < 1) {
    for (let k = 0; k < 14; k++) {
      const ang = k / 14 * Math.PI * 2 + 0.3, d = 6 + 70 * easeOutCubic(bs) * (0.6 + 0.4 * hash(k));
      ctx.fillStyle = rgba(GOLD2, (1 - bs) * 0.9);
      ctx.beginPath(); ctx.arc(cx + Math.cos(ang) * d, cy + Math.sin(ang) * d, 2.2 * (1 - bs) + 0.6, 0, Math.PI * 2); ctx.fill();
    }
    const gg = ctx.createRadialGradient(cx, cy, 0, cx, cy, 90);
    gg.addColorStop(0, rgba(GOLD2, 0.6 * (1 - bs))); gg.addColorStop(1, rgba(GOLD2, 0));
    ctx.fillStyle = gg; ctx.fillRect(cx - 90, cy - 90, 180, 180);
  }
}

// snow kicked up behind the ball (closed form, deterministic)
function drawSpray(S) {
  if (S.t < TL.tIntro + 0.5 || ballAlpha(S) < 0.5) return;
  const P = S.pal;
  for (let j = Math.max(0, S.i - 36); j <= S.i; j++) {
    const sp = Math.abs(F.spd[j]); if (sp < 60) continue;
    const n = Math.min(7, Math.floor(sp / 160) + 1), rj = F.r[j], wxj = yearX(F.y[j]);
    const age = (S.i - j) / FPS;
    for (let k = 0; k < n; k++) {
      const h = h2(j, k);
      const vx = -(40 + 160 * h) * (0.4 + sp / 900), vy = -(90 + 220 * h2(k, j)) * (0.5 + Math.min(1, sp / 700) * 0.7);
      const x = SX(S, wxj - rj * 0.6) + vx * age, y = SY(S, gnd(wxj)) - 4 + vy * age + 520 * age * age;
      const a = (1 - age / 0.6) * 0.8; if (a <= 0) continue;
      ctx.fillStyle = rgba(mixc(P.lit, WHITE, 0.5), a);
      ctx.beginPath(); ctx.arc(x, y, 1.2 + 2.2 * h + rj * 0.012, 0, Math.PI * 2); ctx.fill();
    }
  }
}

function drawSparkles(S) {
  const P = S.pal;
  const k0 = Math.floor(S.camX / 40), k1 = Math.floor((S.camX + W) / 40);
  for (let k = k0; k <= k1; k++) {
    if (hash(k * 1.37) > 0.45) continue;
    const wx = (k + hash(k * 2.1)) * 40, dy = 30 + 230 * hash(k * 3.3);
    const tw = Math.sin(S.t * 2.2 + k * 1.7); if (tw < 0.55) continue;
    const a = (tw - 0.55) / 0.45 * (0.5 + 0.5 * (1 - Math.max(P.stars, 0) * 0.6));
    const x = SX(S, wx), y = SY(S, gnd(wx)) + dy;
    ctx.fillStyle = rgba(mixc(WHITE, P.glow, 0.3), a);
    ctx.fillRect(x - 0.8, y - 3.5, 1.6, 7); ctx.fillRect(x - 3.5, y - 0.8, 7, 1.6);
  }
}

function drawForeground(S) {
  const P = S.pal, par = 1.45;
  const col = mixc(mixc([22, 44, 50], P.top, 0.35), P.shade, 0.25);
  const snowCol = mixc(P.lit, WHITE, 0.2);
  const k0 = Math.floor((S.camX * par - 600) / 1500), k1 = Math.floor((S.camX * par + W + 600) / 1500);
  for (let k = k0; k <= k1; k++) {
    if (hash(k * 8.1) < 0.35) continue;
    const wx = (k + hash(k * 3.9)) * 1500;
    const sx = wx - S.camX * par;
    const h = 210 + 90 * hash(k * 2.2);
    pine(sx, H + 60 + S.pan * 1.3, h, col, snowCol, k + 77);
  }
}

function drawSnowfall(S, Wt) {
  if (Wt.snow <= 0.01) return;
  const P = S.pal;
  const layers = [[180, 1.0, 1.8, 38, 0.25, 0.55], [110, 2.0, 3.0, 70, 0.7, 0.75], [34, 3.6, 6.0, 120, 1.35, 0.85]];
  layers.forEach(([n, s0, s1, v, par, al], li) => {
    const cnt = Math.floor(n * Math.min(1.6, Wt.snow));
    for (let k = 0; k < cnt; k++) {
      const hx = hash(k * 7.31 + li * 100), hy = hash(k * 3.17 + li * 50), hs = hash(k * 1.91 + li * 70);
      const sp = v * (0.75 + 0.5 * hs);
      const wind = Wt.wind * 260 * par;
      let x = hx * (W + 200) - S.camX * par * 0.6 - S.t * wind + Math.sin(S.t * (0.6 + hs) + k) * 18 * par;
      let y = hy * (H + 100) + S.t * sp * (1 + Wt.wind * 0.8) + S.pan * par * 0.3;
      x = ((x % (W + 200)) + (W + 200)) % (W + 200) - 100;
      y = ((y % (H + 100)) + (H + 100)) % (H + 100) - 50;
      const s = lerp(s0, s1, hs);
      ctx.fillStyle = rgba(mixc(WHITE, P.lit, 0.3), al * Math.min(1, Wt.snow) * (0.6 + 0.4 * hs));
      ctx.beginPath(); ctx.arc(x, y, s, 0, Math.PI * 2); ctx.fill();
    }
  });
}

// ---------------------------------------------------------------- UI
const CARD_X = 1060, CARD_W = 780, CARD_Y = 96;
const cardCache = new Map();
function cardLayout(e) {
  if (cardCache.has(e)) return cardCache.get(e);
  font('SerifM', 31);
  const lines = wrapBalanced(e.body, CARD_W - 80);
  let h = 40 + 46 + 18 + 62 + 14 + lines.length * 48 + 30;
  if (e.kind === 'big') h += 150;
  const L = { lines, h };
  cardCache.set(e, L); return L;
}
function fmtAge(e) { return e.age + ' 岁'; }
function drawCard(S, e) {
  const fin = TL.bgm ? 0.22 : 0.45;
  const a = win(S.t, e.tIn, e.tOut, fin, 0.45);
  if (a <= 0.003) return;
  const L = cardLayout(e);
  const inU = TL.bgm ? easeOutBack((S.t - e.tIn) / 0.32, 1.2) : easeOutCubic((S.t - e.tIn) / 0.6), outU = smooth(e.tOut - 0.45, e.tOut, S.t);
  const x = CARD_X + (1 - inU) * 50 - outU * 30, y = CARD_Y;
  ctx.save(); ctx.globalAlpha = a;
  ctx.shadowColor = 'rgba(0,0,0,0.35)'; ctx.shadowBlur = 40; ctx.shadowOffsetY = 10;
  roundRect(x, y, CARD_W, L.h, 18);
  const g = ctx.createLinearGradient(x, y, x + CARD_W, y + L.h);
  g.addColorStop(0, 'rgba(10,16,34,0.72)'); g.addColorStop(1, 'rgba(14,20,40,0.58)');
  ctx.fillStyle = g; ctx.fill();
  ctx.shadowColor = 'transparent';
  ctx.strokeStyle = 'rgba(255,255,255,0.13)'; ctx.lineWidth = 1.5; ctx.stroke();
  ctx.fillStyle = rgba(GOLD); roundRect(x, y + 26, 5, L.h - 52, 2.5); ctx.fill();
  let cy = y + 40 + 40;
  font('Barlow', 50); ctx.textAlign = 'left'; ctx.fillStyle = rgba(GOLD2); ctx.fillText(String(e.year), x + 40, cy);
  const yw = ctx.measureText(String(e.year)).width;
  font('SerifM', 28); ctx.fillStyle = 'rgba(255,255,255,0.72)'; ctx.fillText(' · ' + fmtAge(e), x + 40 + yw + 4, cy - 4);
  cy += 18;
  if (e.kind === 'big') {
    cy += 128;
    let s = e.big;
    if (e.big.includes('55,000')) {
      const u = easeOutCubic((S.t - e.tIn - 0.5) / 1.8);
      const v = Math.round(Math.exp(Math.log(55000) * u));
      s = '1 → ' + v.toLocaleString('en-US');
    }
    if (e.hit_t !== undefined && S.t > e.hit_t - 0.05) {
      const k = Math.exp(-Math.pow((S.t - e.hit_t - 0.08) / 0.16, 2));
      ctx.save(); ctx.translate(x + 36, cy); ctx.scale(1 + 0.14 * k, 1 + 0.14 * k);
      ctx.shadowColor = rgba(GOLD2, 0.9 * k); ctx.shadowBlur = 40 * k;
      font('Barlow', 150); ctx.fillStyle = rgba(mixc(GOLD2, WHITE, 0.6 * k)); ctx.fillText(s, 0, 0);
      ctx.restore();
    } else { font('Barlow', 150); ctx.fillStyle = rgba(GOLD2); ctx.fillText(s, x + 36, cy); }
    cy += 22;
  }
  cy += 56;
  font('SerifK', 54); ctx.fillStyle = '#fff'; ctx.fillText(e.title, x + 40, cy);
  cy += 14;
  font('SerifM', 31);
  for (let k = 0; k < L.lines.length; k++) {
    cy += 48;
    const la = (e.hit_t !== undefined && k >= 1) ? smooth(e.hit_t - 0.02, e.hit_t + 0.2, S.t)
             : smooth(e.tIn + 0.2 + k * 0.18, e.tIn + 0.6 + k * 0.18, S.t);
    drawRuns(L.lines[k], x + 40, cy, [236, 240, 248], GOLD2, 0.92 * la);
  }
  ctx.restore();
}

function drawQuote(S, e) {
  const a = win(S.t, e.tIn, e.tOut, 0.7, 0.8);
  if (a <= 0.003) return;
  // dim the world
  ctx.fillStyle = rgba([4, 8, 20], (e.dim ? 0.8 : 0.72) * a); ctx.fillRect(0, 0, W, H);
  const vg = ctx.createRadialGradient(W / 2, H / 2, 300, W / 2, H / 2, 1150);
  vg.addColorStop(0, 'rgba(0,0,0,0)'); vg.addColorStop(1, rgba([0, 0, 0], 0.55 * a));
  ctx.fillStyle = vg; ctx.fillRect(0, 0, W, H);
  const n = e.zh.length, enL = e.en.split('\n');
  const lh = 98, blockH = n * lh + 36 + enL.length * 46 + 70;
  let y = H / 2 - blockH / 2 + 40;
  font('SerifK', 200); ctx.textAlign = 'center'; ctx.fillStyle = rgba(GOLD, 0.22 * a); ctx.fillText('“', W / 2, y + 30);
  const q0 = TL.bgm ? 0.0 : 0.35, qs = TL.bgm ? 60 / TL.bpm : 0.45;
  for (let k = 0; k < n; k++) {
    const la = smooth(e.tIn + q0 + k * qs, e.tIn + q0 + 0.6 + k * qs, S.t) * a;
    const dy = (1 - easeOutCubic((S.t - e.tIn - q0 - k * qs) / 0.7)) * 18;
    y += lh;
    ctx.save(); ctx.shadowColor = 'rgba(0,0,0,0.6)'; ctx.shadowBlur = 18;
    textC(e.zh[k], W / 2, y + dy, 'SerifB', 66, WHITE, la, 2);
    ctx.restore();
  }
  y += 34;
  const ea = smooth(e.tIn + q0 + 0.25 + n * qs, e.tIn + q0 + 1.1 + n * qs, S.t) * a;
  ctx.font = 'italic 600 40px Corm';
  for (const l of enL) { y += 48; ctx.fillStyle = rgba([232, 238, 250], 0.86 * ea); ctx.fillText(l, W / 2, y); }
  y += 70;
  const sa = smooth(e.tIn + q0 + 0.6 + (n + 1) * qs, e.tIn + q0 + 1.5 + (n + 1) * qs, S.t) * a;
  textC('—— ' + e.src, W / 2, y, 'SerifM', 28, GOLD2, 0.9 * sa, 1);
}

function fmtNW(v) {
  const sig = (x, d) => { const p = Math.pow(10, d - 1 - Math.floor(Math.log10(x))); return Math.round(x * p) / p; };
  if (v < 1e4) return '约 ' + sig(v, 2).toLocaleString('en-US') + ' 美元';
  if (v < 1e8) return '约 ' + sig(v / 1e4, 2).toLocaleString('en-US') + ' 万美元';
  return '约 ' + sig(v / 1e8, 2).toLocaleString('en-US') + ' 亿美元';
}
function drawHUD(S) {
  const a = smooth(TL.tIntro + 0.4, TL.tIntro + 1.6, S.t) * (1 - smooth(E.cardOut - 0.6, E.cardOut + 0.4, S.t));
  if (a <= 0) return;
  let q = 0; for (const e of EV) if (e.kind === 'quote') q = Math.max(q, win(S.t, e.tIn, e.tOut, 0.6, 0.6));
  const A = a * (1 - 0.85 * q);
  const vg = ctx.createRadialGradient(150, 90, 0, 150, 90, 520);
  vg.addColorStop(0, rgba([4, 10, 28], 0.42 * A)); vg.addColorStop(1, rgba([4, 10, 28], 0));
  ctx.fillStyle = vg; ctx.fillRect(0, 0, 700, 420);
  ctx.save(); ctx.shadowColor = 'rgba(0,0,0,0.45)'; ctx.shadowBlur = 16;
  let yr = Math.floor(S.y), age = Math.max(0, Math.floor(S.y - Y0));
  for (const e of EV) if (e.kind !== 'quote' && S.t >= e.tIn && S.t <= e.tOut) { yr = e.year; age = e.age; }
  font('Barlow', 120); ctx.textAlign = 'left'; ctx.fillStyle = rgba(WHITE, A); ctx.fillText(String(yr), 84, 176);
  const w = ctx.measureText(String(yr)).width;
  font('SerifB', 40); ctx.fillStyle = rgba(GOLD2, A); ctx.fillText(age + ' 岁', 84 + w + 22, 172);
  font('SerifM', 28); ctx.fillStyle = rgba([235, 240, 250], 0.88 * A);
  ctx.fillText('身家  ' + (S.y < 1941.8 ? '—' : fmtNW(S.nw)), 88, 230);
  ctx.restore();
  // life bar
  const bx0 = 200, bx1 = 1720, by = 1036;
  const bg = ctx.createLinearGradient(0, H - 150, 0, H);
  bg.addColorStop(0, rgba([4, 8, 22], 0)); bg.addColorStop(1, rgba([4, 8, 22], 0.5 * A));
  ctx.fillStyle = bg; ctx.fillRect(0, H - 150, W, 150);
  const px = y => lerp(bx0, bx1, (y - 1930) / (2027 - 1930));
  ctx.fillStyle = rgba(WHITE, 0.28 * A); ctx.fillRect(bx0, by - 1.5, bx1 - bx0, 3);
  const cur = px(S.y);
  const pg = ctx.createLinearGradient(bx0, 0, cur, 0);
  pg.addColorStop(0, rgba(GOLD, 0.6 * A)); pg.addColorStop(1, rgba(GOLD2, A));
  ctx.fillStyle = pg; ctx.fillRect(bx0, by - 2, cur - bx0, 4);
  font('Barlow', 24); ctx.textAlign = 'center';
  for (const d of [1930, 1950, 1970, 1990, 2010, 2026]) {
    ctx.fillStyle = rgba(WHITE, 0.6 * A); ctx.fillText(String(d), px(d), by - 16);
  }
  for (const e of EV) {
    const ex = px(e.y), done = S.y >= e.y - 0.01;
    ctx.fillStyle = rgba(done ? GOLD2 : WHITE, (done ? 0.95 : 0.45) * A);
    ctx.beginPath(); ctx.arc(ex, by, e.kind === 'quote' ? 2.2 : 3.4, 0, Math.PI * 2); ctx.fill();
  }
  const gg = ctx.createRadialGradient(cur, by, 0, cur, by, 22);
  gg.addColorStop(0, rgba(WHITE, 0.9 * A)); gg.addColorStop(1, rgba(WHITE, 0));
  ctx.fillStyle = gg; ctx.fillRect(cur - 22, by - 22, 44, 44);
  ctx.fillStyle = rgba(WHITE, A); ctx.beginPath(); ctx.arc(cur, by, 6, 0, Math.PI * 2); ctx.fill();
}

// ---------------------------------------------------------------- intro / ending
function snowflake(x, y, s, a, rot) {
  ctx.save(); ctx.translate(x, y); ctx.rotate(rot);
  const gg = ctx.createRadialGradient(0, 0, 0, 0, 0, s * 3.2);
  gg.addColorStop(0, rgba([220, 235, 255], 0.5 * a)); gg.addColorStop(1, rgba([220, 235, 255], 0));
  ctx.fillStyle = gg; ctx.fillRect(-s * 3.2, -s * 3.2, s * 6.4, s * 6.4);
  ctx.strokeStyle = rgba(WHITE, a); ctx.lineWidth = Math.max(1.2, s * 0.09); ctx.lineCap = 'round';
  for (let k = 0; k < 6; k++) {
    ctx.rotate(Math.PI / 3);
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, -s);
    ctx.moveTo(0, -s * 0.5); ctx.lineTo(-s * 0.22, -s * 0.72); ctx.moveTo(0, -s * 0.5); ctx.lineTo(s * 0.22, -s * 0.72);
    ctx.moveTo(0, -s * 0.75); ctx.lineTo(-s * 0.14, -s * 0.88); ctx.moveTo(0, -s * 0.75); ctx.lineTo(s * 0.14, -s * 0.88);
    ctx.stroke();
  }
  ctx.restore();
}

function drawIntro(S) {
  const t = S.t, I = IN;
  if (t > TL.tIntro + 0.5) return;
  // black veil until the title leaves
  const veil = 1 - smooth(I.titleOut, TL.tIntro - 0.2, t);
  if (veil > 0) { ctx.fillStyle = rgba([2, 3, 8], veil); ctx.fillRect(0, 0, W, H); }
  // part 1: the news
  const a1 = win(t, I.date, I.out1 + 0.8, 0.8, 0.8);
  if (a1 > 0) {
    textC('2026 年 12 月 1 日', W / 2, 420, 'SerifM', 36, GOLD2, a1 * smooth(I.date, I.date + 0.8, t), 10);
    textC('沃伦·巴菲特在奥马哈安详辞世', W / 2, 530, 'SerifB', 68, WHITE, a1 * smooth(I.name, I.name + 0.9, t), 4);
    textC('享年 96 岁', W / 2, 630, 'SerifM', 46, [225, 230, 240], a1 * smooth(I.age, I.age + 0.9, t), 6);
  }
  // part 2: the snowball quote
  const a2 = win(t, I.said, I.out2 + 0.8, 0.6, 0.8);
  if (a2 > 0) {
    textC('他曾说：', W / 2, 340, 'SerifM', 34, GOLD2, a2 * smooth(I.said, I.said + 0.7, t), 6);
    textC('人生就像滚雪球。', W / 2, 470, 'SerifB', 80, WHITE, a2 * smooth(I.q1, I.q1 + 0.9, t), 6);
    textC('重要的是，找到很湿的雪，和很长的坡。', W / 2, 578, 'SerifB', 56, WHITE, a2 * smooth(I.q2, I.q2 + 0.9, t), 3);
    ctx.font = 'italic 500 36px Corm'; ctx.textAlign = 'center';
    ctx.fillStyle = rgba([220, 228, 240], 0.75 * a2 * smooth(I.qen, I.qen + 1.0, t));
    ctx.fillText('“Life is like a snowball. The important thing is finding wet snow and a really long hill.”', W / 2, 668);
  }
  // part 3: title
  const a3 = win(t, I.title, I.titleOut + 0.9, 1.0, 0.9);
  if (a3 > 0) {
    const sc = 1 + 0.03 * smooth(I.title, I.titleOut + 1, t);
    ctx.save(); ctx.translate(W / 2, 470); ctx.scale(sc, sc);
    ctx.shadowColor = rgba([180, 210, 255], 0.6 * a3); ctx.shadowBlur = 50;
    textC('雪  球', 0, 0, 'SerifK', 220, WHITE, a3, 30);
    ctx.restore();
    textC('沃伦·巴菲特的一生', W / 2, 620, 'SerifB', 50, [235, 240, 250], a3 * smooth(I.title + 0.5, I.title + 1.4, t), 12);
    textC('1930  —  2026', W / 2, 700, 'Barlow', 46, GOLD2, a3 * smooth(I.title + 0.9, I.title + 1.8, t), 10);
  }
  // the first snowflake: falls through the whole intro and lands where the ball is born
  const f0 = I.said - 0.4, f1 = TL.tIntro;
  if (t > f0 && t < f1 + 0.05) {
    const u = (t - f0) / (f1 - f0);
    const gy = SY(S, gnd(S.wx));
    const u2 = smooth(IN.titleOut - 0.3, f1, t);
    const yy = lerp(lerp(-40, 330, smooth(f0, IN.titleOut, t)), gy - 8, Math.pow(u2, 1.6));
    const xx = lerp(W / 2 + 560, BALL_SX, smooth(0, 0.85, u2)) + Math.sin(t * 1.3) * 40 * (1 - u2);
    snowflake(xx, yy, lerp(20, 9, u), smooth(f0, f0 + 1, t), t * 0.5);
  }
}

// ending: the snowball turns into stars
const NP = 1100;
let PT = null;
function initParticles() {
  PT = [];
  for (let k = 0; k < NP; k++) {
    const ang = hash(k * 1.11) * Math.PI * 2, rr = Math.sqrt(hash(k * 2.22));
    PT.push({ ang, rr, te: E.dissolve + 2.6 * Math.pow(hash(k * 3.33), 0.8), dur: 4.2 + 3.6 * hash(k * 4.44),
              tx: hash(k * 5.55) * W, ty: 30 + Math.pow(hash(k * 6.66), 1.25) * 820, s: 0.9 + 2.0 * Math.pow(hash(k * 7.77), 2),
              w: hash(k * 8.88) * 6.28, sw: 40 + 120 * hash(k * 9.99) });
  }
}
function drawDissolve(S) {
  if (S.t < E.dissolve) return;
  if (!PT) initParticles();
  const P = S.pal;
  const cx = BALL_SX, cy0 = SY(S, gnd(yearX(Y1))) - F.r[TL.nF - 1];
  ctx.globalCompositeOperation = 'lighter';
  for (let k = 0; k < NP; k++) {
    const p = PT[k];
    if (S.t < p.te) continue;
    const u = clamp((S.t - p.te) / p.dur, 0, 1);
    const e = easeInOutCubic(u);
    const r0 = F.r[TL.nF - 1];
    const x0 = cx + Math.cos(p.ang) * p.rr * r0, y0 = cy0 + Math.sin(p.ang) * p.rr * r0;
    const sway = Math.sin(Math.PI * u) * p.sw;
    const x = lerp(x0, p.tx, e) + Math.sin(p.w + S.t * 0.9) * sway * 0.6;
    const y = lerp(y0, p.ty, e) - Math.sin(Math.PI * u) * 120 + Math.cos(p.w + S.t * 0.7) * sway * 0.3;
    const warm = 1 - smooth(0, 0.7, u);
    const tw = u < 1 ? 1 : 0.55 + 0.45 * Math.sin(S.t * (1.3 + p.w * 0.4) + k);
    const col = mixc([200, 220, 255], [255, 214, 150], warm);
    const a = smooth(0, 0.06, u) * tw * (1 - smooth(E.fade, E.T, S.t) * 0);
    const s = p.s * (1 + warm * 0.8);
    ctx.fillStyle = rgba(col, a * 0.9);
    ctx.beginPath(); ctx.arc(x, y, s, 0, Math.PI * 2); ctx.fill();
    if (p.s > 2.3) {
      ctx.fillStyle = rgba(col, a * 0.25); ctx.beginPath(); ctx.arc(x, y, s * 3.2, 0, Math.PI * 2); ctx.fill();
    }
  }
  ctx.globalCompositeOperation = 'source-over';
}

function drawEnding(S) {
  const t = S.t;
  if (t < E.stop) return;
  const a1 = win(t, E.txt1, E.txtOut, 1.0, 1.0), a2 = win(t, E.txt2, E.txtOut, 1.0, 1.0);
  if (a1 > 0) textC('2010 年，他承诺：99% 以上的财富，都将回馈社会。', W / 2, 250, 'SerifB', 52, WHITE, a1, 3);
  if (a2 > 0) textC('滚了 96 年的雪球，化作了漫天星光。', W / 2, 340, 'SerifB', 52, GOLD2, a2, 3);
  const an = smooth(E.name, E.name + 1.6, t);
  if (an > 0) {
    ctx.save(); ctx.shadowColor = rgba([150, 190, 255], 0.5 * an); ctx.shadowBlur = 40;
    textC('沃伦·巴菲特', W / 2, 430, 'SerifK', 116, WHITE, an, 18);
    ctx.restore();
    ctx.font = '500 38px Corm'; ctx.letterSpacing = '14px'; ctx.textAlign = 'center';
    ctx.fillStyle = rgba([220, 228, 245], 0.8 * smooth(E.name + 0.6, E.name + 2.0, t)); ctx.fillText('WARREN EDWARD BUFFETT', W / 2 + 7, 504);
    ctx.letterSpacing = '0px';
    textC('1930.8.30  —  2026.12.1', W / 2, 582, 'Barlow', 48, GOLD2, smooth(E.name + 1.0, E.name + 2.4, t), 6);
  }
  const al = smooth(E.line, E.line + 1.4, t);
  if (al > 0) textC('他把一生，活成了复利。', W / 2, 720, 'SerifB', 62, WHITE, al, 6);
  const at = smooth(E.thanks, E.thanks + 1.4, t);
  if (at > 0) textC('谢谢您，巴菲特先生。', W / 2, 800, 'SerifM', 38, [225, 230, 242], 0.85 * at, 6);
  const ao = smooth(E.note, E.note + 1.5, t);
  if (ao > 0) textC('资料：伯克希尔·哈撒韦股东信及公开报道 · 身家为公开报道估算，仅作示意', W / 2, 1040, 'SansM', 20, WHITE, 0.4 * ao, 1);
}

// ---------------------------------------------------------------- frame
function renderFrame(i) {
  i = clamp(i | 0, 0, TL.nF - 1);
  const S = frameState(i);
  const Wt = weather(S);
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
  drawSky(S);
  drawMountains(S);
  drawGround(S);
  drawFlags(S);
  drawTrail(S);
  drawSpray(S);
  drawBall(S);
  drawPosts(S);
  drawSparkles(S);
  drawForeground(S);
  if (Wt.wind > 0.01) {
    const k = Math.min(1, Wt.wind);
    const sg = ctx.createLinearGradient(0, 0, 0, H);
    sg.addColorStop(0, rgba([22, 28, 50], 0.5 * k)); sg.addColorStop(0.6, rgba([40, 48, 72], 0.32 * k)); sg.addColorStop(1, rgba([30, 36, 58], 0.2 * k));
    ctx.fillStyle = sg; ctx.fillRect(0, 0, W, H);
  }
  drawSnowfall(S, Wt);
  // vignette
  const vg = ctx.createRadialGradient(W / 2, H * 0.55, H * 0.45, W / 2, H * 0.55, H * 1.05);
  vg.addColorStop(0, 'rgba(0,0,0,0)'); vg.addColorStop(1, 'rgba(0,0,0,0.35)');
  ctx.fillStyle = vg; ctx.fillRect(0, 0, W, H);
  drawDissolve(S);
  if (!CLEAN) {
    drawHUD(S);
    for (const e of EV) if (e.kind !== 'quote') drawCard(S, e);
    for (const e of EV) if (e.kind === 'quote') drawQuote(S, e);
    for (const e of EV) if (e.hit_t !== undefined && S.t >= e.hit_t - 0.02 && S.t < e.hit_t + 1.5) {
      const k = Math.exp(-(S.t - e.hit_t + 0.02) / 0.32);
      const fg = ctx.createRadialGradient(1450, 260, 0, 1450, 260, 1300);
      fg.addColorStop(0, rgba([255, 236, 190], 0.5 * k)); fg.addColorStop(1, rgba([255, 220, 160], 0.12 * k));
      ctx.globalCompositeOperation = 'lighter'; ctx.fillStyle = fg; ctx.fillRect(0, 0, W, H);
      ctx.globalCompositeOperation = 'source-over';
    }
    drawEnding(S);
  }
  drawIntro(S);
  const fade = smooth(E.fade, E.T - 0.4, S.t);
  if (fade > 0) { ctx.fillStyle = rgba([0, 0, 0], fade); ctx.fillRect(0, 0, W, H); }
}

(async () => {
  TL = await (await fetch('/build/timeline.json')).json();
  F = TL.f; EV = TL.events; FPS = TL.fps; PXY = TL.pxy; Y0 = TL.y0; Y1 = TL.y1; E = TL.end; IN = TL.intro;
  const fams = ['SerifK', 'SerifB', 'SerifM', 'SansM', 'Barlow'];
  await Promise.all(fams.map(f => document.fonts.load(`40px ${f}`, '雪球巴菲特1930')));
  await document.fonts.load('italic 500 40px Corm', 'Life'); await document.fonts.load('500 40px Corm', 'WARREN');
  window.renderFrame = renderFrame;
  window.READY = true;
})();
