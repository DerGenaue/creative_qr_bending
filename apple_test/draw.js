// Draws test codes: scanner_test/codes.js plus extra changes painted on top.
// stdin: [{code: {...}, extra: {...}, text}], stdout: [svg]
const Codes = require('../scanner_test/codes.js');
const BASE = 10; // pixels per point of the 45 x 45 grid

function overlay(q, drawn, extra) {
  const n = drawn.n, px = drawn.px, off = Math.floor((drawn.size - n * px) / 2);
  const out = [];
  const colour = d => (d ? '#000000' : '#ffffff');
  const box = (d, x, y, w, h) =>
    out.push(`<rect x="${off + x * px}" y="${off + y * px}" width="${w * px}" height="${h * px}" fill="${colour(d)}"/>`);
  const disc = (d, x, y, r) => out.push(`<circle cx="${off + x * px}" cy="${off + y * px}" r="${r * px}" fill="${colour(d)}"/>`);
  const shape = (round, d, x, y, w) => (round ? disc(d, x, y, w / 2) : box(d, x - w / 2, y - w / 2, w, w));
  const random = Codes.random(97);

  // the dotted lines run under some small markers: leave those as they are
  const inMarker = (r, c) => q.align.some(([a, b]) => Math.abs(r - a) < 3 && Math.abs(c - b) < 3);
  if (extra.timing) { // blank | inverted
    for (let i = 8; i < n - 8; i++) {
      const d = extra.timing === 'inverted' ? i % 2 : 0;
      if (!inMarker(6, i)) box(d, i, 6, 1, 1);
      if (!inMarker(i, 6)) box(d, 6, i, 1, 1);
    }
  }
  if (extra.format === 'both destroyed') { // codes.js can only destroy one copy at a time
    let word = 0;
    const away = w => Math.min(...Codes.FMT_ALL.map(v => Codes.weight(v ^ w)));
    while (away(word) < 5) word = (random() * 32768) | 0;
    q.fmt.forEach((places, i) => places.forEach(([r, c]) => box((word >> i) & 1, c, r, 1, 1)));
  }
  if (extra.align) { // {which: 'others' | 'bottom-right', as: 'blank' | 'noise' | 'round' | 'ring-only' | 'dot-only' | 'moved', by}
    for (const [a, b] of q.align) {
      const last = a === n - 7 && b === n - 7;
      if (last !== (extra.align.which === 'bottom-right')) continue;
      const x = b + 0.5, y = a + 0.5, as = extra.align.as;
      if (as === 'noise') {
        for (let r = -2; r < 3; r++) for (let c = -2; c < 3; c++) box(random() < 0.5, b + c, a + r, 1, 1);
        continue;
      }
      box(0, b - 2, a - 2, 5, 5);
      for (let i = -2; i < 3; i++) { // a dotted line through the marker goes on
        if (a === 6) box((b + i) % 2 === 0, b + i, 6, 1, 1);
        if (b === 6) box((a + i) % 2 === 0, 6, a + i, 1, 1);
      }
      if (as === 'blank') continue;
      const round = as === 'round', dx = as === 'moved' ? extra.align.by : 0;
      if (as !== 'dot-only') {
        shape(round, 1, x + dx, y + dx, 5);
        shape(round, 0, x + dx, y + dx, 3);
      }
      if (as !== 'ring-only') shape(round, 1, x + dx, y + dx, 1);
    }
  }
  if (extra.finder) { // {which: [0,1,2], ring, gap, core, round, absent}
    const f = { ring: 1, gap: 1, core: 3, round: false, which: [0, 1, 2], ...extra.finder };
    const at = [[3.5, 3.5], [n - 3.5, 3.5], [3.5, n - 3.5]];
    for (const m of f.which) {
      const [x, y] = at[m];
      box(0, x - 3.5, y - 3.5, 7, 7);
      if (f.absent) continue;
      if (f.ring > 0) {
        shape(f.round, 1, x, y, 7);
        shape(f.round, 0, x, y, 7 - 2 * f.ring);
      }
      const core = f.core === undefined ? 7 - 2 * f.ring - 2 * f.gap : f.core;
      if (core > 0) shape(f.round, 1, x, y, core);
    }
  }
  return out.join('');
}

const jobs = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(jobs.map(j => {
  const drawn = Codes.draw(j.code, j.text, { px: BASE });
  const q = Codes.points(j.code, j.text);
  return drawn.svg.replace('</svg>', overlay(q, drawn, j.extra) + '</svg>');
})));
