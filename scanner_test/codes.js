/* Builds every test code: a real QR code plus a list of changes, drawn as SVG paths.
   Works in the browser (window.Codes) and in Node (module.exports). No outside requests.
   A code is {feature: level}, for example {cm_circle:1, tl_mix:1, quiet:2}. {} is the plain standard code. */
(function (root) {
  'use strict';
  const STAGE = 72; // the white square around every code, in points of the base grid
  const BASE = 7; // size 7 of the standard = 45 x 45 points: several small markers, and size information
  const EC = { 7: [20, 2], 13: [26, 4], 20: [28, 8], 27: [30, 12] };   // level L: repair bytes per block, blocks

  /* ---------- QR encoder (byte mode, level L) ---------- */
  const EXP = new Uint8Array(512),
    LOG = new Uint8Array(256);
  for (let i = 0, x = 1; i < 255; i++) {
    EXP[i] = EXP[i + 255] = x;
    LOG[x] = i;
    x = (x << 1) ^ (x & 128 ? 285 : 0);
  }
  function repairBytes(data, count) {
    let g = [1];
    for (let i = 0; i < count; i++) {
      const h = new Array(g.length + 1).fill(0);
      g.forEach((c, j) => {
        h[j] ^= c;
        if (c) h[j + 1] ^= EXP[LOG[c] + i];
      });
      g = h;
    }
    const r = data.concat(new Array(count).fill(0));
    for (let i = 0; i < data.length; i++)
      if (r[i]) {
        const l = LOG[r[i]];
        for (let j = 1; j <= count; j++) if (g[j]) r[i + j] ^= EXP[LOG[g[j]] + l];
      }
    return r.slice(data.length);
  }
  function withCheck(value, gen, count) {
    let r = value << count;
    const len = x => 32 - Math.clz32(x);
    while (len(r) > count) r ^= gen << (len(r) - count - 1);
    return (value << count) | r;
  }
  const formatWord = mask => withCheck((1 << 3) | mask, 0x537, 10) ^ 0x5412; // level L = 01
  const formatAny = v => withCheck(v, 0x537, 10) ^ 0x5412;
  const sizeWord = version => withCheck(version, 0x1f25, 12);
  const weight = x => {
    let n = 0;
    while (x) {
      x &= x - 1;
      n++;
    }
    return n;
  };
  const MASK = [
    (r, c) => (r + c) % 2,
    r => r % 2,
    (r, c) => c % 3,
    (r, c) => (r + c) % 3,
    (r, c) => ((r >> 1) + ((c / 3) | 0)) % 2,
    (r, c) => ((r * c) % 2) + ((r * c) % 3),
    (r, c) => (((r * c) % 2) + ((r * c) % 3)) % 2,
    (r, c) => (((r + c) % 2) + ((r * c) % 3)) % 2,
  ];
  function alignAt(v) {
    const k = ((v / 7) | 0) + 2,
      last = 4 * v + 10,
      step = 2 * Math.ceil((last - 6) / (2 * (k - 1))),
      a = [6];
    for (let i = k - 2; i >= 0; i--) a.push(last - step * i);
    return a;
  }

  function encode(text, v) {
    const n = 17 + 4 * v,
      M = [],
      K = [];
    for (let r = 0; r < n; r++) {
      M.push(new Uint8Array(n));
      K.push(new Array(n).fill(''));
    }
    const put = (r, c, d, k) => {
      if (r >= 0 && c >= 0 && r < n && c < n) {
        M[r][c] = d ? 1 : 0;
        K[r][c] = k;
      }
    };
    for (let i = 8; i < n - 8; i++) {
      put(6, i, i % 2 === 0, 'timing');
      put(i, 6, i % 2 === 0, 'timing');
    }
    for (const [a, b] of [
      [0, 0],
      [0, n - 7],
      [n - 7, 0],
    ])
      for (let r = -1; r < 8; r++)
        for (let c = -1; c < 8; c++) {
          const q = Math.max(Math.abs(r - 3), Math.abs(c - 3));
          put(a + r, b + c, q < 2 || q === 3, q < 4 ? 'finder' : 'strip');
        }
    const P = alignAt(v),
      align = [],
      last = P[P.length - 1];
    for (const a of P)
      for (const b of P) if (!((a === 6 && b === 6) || (a === 6 && b === last) || (a === last && b === 6))) align.push([a, b]);
    for (const [a, b] of align)
      for (let r = -2; r < 3; r++)
        for (let c = -2; c < 3; c++) put(a + r, b + c, Math.max(Math.abs(r), Math.abs(c)) !== 1, 'align');
    const fmt = [],
      size = [];
    for (let i = 0; i < 15; i++) {
      const p =
        i < 8
          ? [
              [i + (i > 5), 8],
              [8, n - 1 - i],
            ]
          : [
              [8, i === 8 ? 7 : 14 - i],
              [n - 15 + i, 8],
            ];
      fmt.push(p);
      p.forEach(q => put(q[0], q[1], 0, 'format'));
    }
    put(n - 8, 8, 1, 'darkpoint');
    if (v >= 7)
      for (let i = 0; i < 18; i++) {
        const a = [(i / 3) | 0, n - 11 + (i % 3)],
          b = [a[1], a[0]],
          d = (sizeWord(v) >> i) & 1;
        size.push([a, b]);
        put(a[0], a[1], d, 'size');
        put(b[0], b[1], d, 'size');
      }
    const cells = [];
    let up = true;
    for (let right = n - 1; right > 0; right -= 2) {
      if (right === 6) right--;
      for (let i = 0; i < n; i++) {
        const r = up ? n - 1 - i : i;
        for (const c of [right, right - 1]) if (!K[r][c]) cells.push([r, c]);
      }
      up = !up;
    }
    const total = cells.length >> 3,
      [check, blocks] = EC[v],
      short = (total / blocks) | 0,
      longer = total % blocks;
    const counts = Array.from({ length: blocks }, (_, b) => short - check + (b >= blocks - longer ? 1 : 0)),
      capacity = counts.reduce((a, b) => a + b);
    const bytes = [...text].map(c => c.charCodeAt(0));
    let bits =
      '0100' +
      bytes.length.toString(2).padStart(v < 10 ? 8 : 16, '0') +
      bytes.map(b => b.toString(2).padStart(8, '0')).join('') +
      '0000';
    while (bits.length % 8) bits += '0';
    const data = bits.match(/.{8}/g).map(b => parseInt(b, 2));
    for (let i = 0; data.length < capacity; i++) data.push(i % 2 ? 17 : 236);
    let at = 0;
    const D = counts.map(k => data.slice(at, (at += k))),
      E = D.map(d => repairBytes(d, check)),
      stream = [],
      blockOf = [];
    for (let i = 0; i < counts[blocks - 1]; i++)
      D.forEach((d, b) => {
        if (i < d.length) {
          stream.push(d[i]);
          blockOf.push(b);
        }
      });
    for (let i = 0; i < check; i++)
      E.forEach((e, b) => {
        stream.push(e[i]);
        blockOf.push(b);
      });
    let best = null;
    for (let m = 0; m < 8; m++) {
      const T = M.map(r => r.slice()),
        w = formatWord(m);
      cells.forEach(([r, c], i) => {
        T[r][c] = (i >> 3 < total ? (stream[i >> 3] >> (7 - (i & 7))) & 1 : 0) ^ (MASK[m](r, c) === 0 ? 1 : 0);
      });
      fmt.forEach((p, i) =>
        p.forEach(([r, c]) => {
          T[r][c] = (w >> i) & 1;
        }),
      );
      const s = penalty(T, n);
      if (!best || s < best.s) best = { s, m, T };
    }
    return { n, v, M: best.T, K, mask: best.m, align, fmt, size, cells, total, blocks, blockOf, repair: check >> 1 };
  }
  function penalty(T, n) {
    let s = 0,
      dark = 0;
    for (let d = 0; d < 2; d++)
      for (let a = 0; a < n; a++) {
        let run = 0,
          prev = -1,
          line = '';
        for (let b = 0; b < n; b++) {
          const x = d ? T[b][a] : T[a][b];
          line += x;
          if (x === prev) {
            run++;
            if (run === 5) s += 3;
            else if (run > 5) s++;
          } else {
            run = 1;
            prev = x;
          }
        }
        for (const p of ['10111010000', '00001011101']) for (let i = line.indexOf(p); i >= 0; i = line.indexOf(p, i + 1)) s += 40;
      }
    for (let r = 0; r < n; r++)
      for (let c = 0; c < n; c++) {
        dark += T[r][c];
        if (r && c && T[r][c] === T[r - 1][c] && T[r][c] === T[r][c - 1] && T[r][c] === T[r - 1][c - 1]) s += 3;
      }
    return s + 10 * (Math.abs((dark * 20) / (n * n) - 10) | 0);
  }

  /* ---------- outlines, half width 1, as points around the centre ---------- */
  const TAU = 2 * Math.PI;
  const rays = (inside, k = 96) =>
    Array.from({ length: k }, (_, i) => {
      const a = (TAU * i) / k;
      let r = 0;
      for (let t = 0; t <= 2; t += 0.01) if (inside(t * Math.cos(a), t * Math.sin(a))) r = t;
      return [r * Math.cos(a), r * Math.sin(a)];
    });
  const polar = (f, k = 96) =>
    Array.from({ length: k }, (_, i) => {
      const a = (TAU * i) / k;
      return [f(a) * Math.cos(a), f(a) * Math.sin(a)];
    });
  const SHAPE = {
    square: [
      [-1, -1],
      [1, -1],
      [1, 1],
      [-1, 1],
    ],
    circle: polar(() => 1),
    squircle: polar(a => 1 / (Math.cos(a) ** 4 + Math.sin(a) ** 4) ** 0.25),
    octagon: (t => [
      [t, -1],
      [1, -t],
      [1, t],
      [t, 1],
      [-t, 1],
      [-1, t],
      [-1, -t],
      [-t, -1],
    ])(Math.SQRT2 - 1),
    diamond: [
      [0, -1],
      [1, 0],
      [0, 1],
      [-1, 0],
    ],
    hexagon: (w => [
      [0, -1],
      [w, -0.5],
      [w, 0.5],
      [0, 1],
      [-w, 0.5],
      [-w, -0.5],
    ])(Math.sqrt(3) / 2),
    turned: (a => {
      const k = Math.cos(a) + Math.sin(a);
      return [
        [-1, -1],
        [1, -1],
        [1, 1],
        [-1, 1],
      ].map(([x, y]) => [(x * Math.cos(a) - y * Math.sin(a)) / k, (x * Math.sin(a) + y * Math.cos(a)) / k]);
    })((15 * Math.PI) / 180),
    star: Array.from({ length: 10 }, (_, k) => {
      const r = k % 2 ? 0.55 : 1,
        a = (k * Math.PI) / 5;
      return [r * Math.sin(a), -r * Math.cos(a)];
    }),
    flower: polar(a => 0.86 + 0.14 * Math.cos(6 * a)),
    leaf: (() => {
      const r = 0.72,
        p = [[-1, -1]];
      for (let i = 0; i <= 16; i++) {
        const a = -Math.PI / 2 + (i * Math.PI) / 32;
        p.push([1 - r + r * Math.cos(a), -1 + r + r * Math.sin(a)]);
      }
      p.push([1, 1]);
      for (let i = 0; i <= 16; i++) {
        const a = Math.PI / 2 + (i * Math.PI) / 32;
        p.push([-1 + r + r * Math.cos(a), 1 - r + r * Math.sin(a)]);
      }
      return p;
    })(),
    heart: rays((x, y) => {
      const X = (x * 1.5) / 1.55,
        Y = -y + 0.15;
      return (X * X + Y * Y - 0.62) ** 3 - 1.15 * X * X * Y ** 3 <= 0;
    }),
  };

  /* ---------- what each feature does. Levels go from mild to harsh. ---------- */
  const LV = {
    cm_thin: [6.8, 6.6, 6.3, 5.9], cm_bold: [7.2, 7.4, 7.7, 8.2], cm_small: [2.6, 2.2, 1.8], cm_large: [3.4, 3.8, 4.2],
    strip: [.1, .25, .5, 1], quiet: [3, 2, 1, 0], am_dotsmall: [.8, .6, .4], am_dotbig: [1.25, 1.6, 2.2],
    fmt_wrong: [1, 2, 3], pt_dark: [.8, .6, .45, .3], pt_light: [.8, .6, .45, .3], pt_shift: [.15, .25, .35],
    damage: [3, 6, 8, 10], contrast: [3, 2, 1.5, 1.25], small: [.7, .5, .35], grid: [13, 20, 27], tilt: [30, 45, 55],
  };
  const CORNER = {
    cm_circle: ['circle', 'circle', 'circle'], cm_soft: ['squircle', 'squircle', 'squircle'], cm_leaf: ['leaf', 'leaf', 'leaf'], cm_octagon: ['octagon', 'octagon', 'octagon'],
    cm_diamond: ['diamond', 'diamond', 'diamond'], cm_hexagon: ['hexagon', 'hexagon', 'hexagon'], cm_turned: ['turned', 'turned', 'turned'], cm_star: ['star', 'star', 'star'], cm_flower: ['flower', 'flower', 'flower'],
    cm_roundcore: ['square', 'square', 'circle'], cm_squarecore: ['circle', 'circle', 'square'], cm_heart: ['square', 'square', 'heart'], cm_starcore: ['square', 'square', 'star'],
  };
  function random(seed) {
    let s = seed >>> 0;
    return () => {
      s = (s + 0x6d2b79f5) >>> 0;
      let t = Math.imul(s ^ (s >>> 15), 1 | s);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function shuffled(a, seed) {
    const r = random(seed),
      b = a.slice();
    for (let i = b.length - 1; i > 0; i--) {
      const j = (r() * (i + 1)) | 0;
      [b[i], b[j]] = [b[j], b[i]];
    }
    return b;
  }
  /* a word that is far from every valid one, so no scanner can mistake it for another value */
  function farWord(bits, valid, away, seed) {
    const r = random(seed);
    for (;;) {
      const w = (r() * 2 ** bits) | 0;
      if (Math.min(...valid.map(v => weight(v ^ w))) >= away) return w;
    }
  }
  const FMT_ALL = Array.from({ length: 32 }, (_, i) => formatAny(i)),
    SIZE_ALL = Array.from({ length: 34 }, (_, i) => sizeWord(i + 7));
  const cache = new Map();
  function plain(text, v) {
    const k = text + v;
    if (!cache.has(k)) {
      if (cache.size > 40) cache.clear();
      cache.set(k, encode(text, v));
    }
    return cache.get(k);
  }

  /* the points after the changes that swap whole points */
  function points(code, text) {
    const v = code.grid ? LV.grid[code.grid - 1] : BASE,
      q = plain(text, v),
      M = q.M.map(r => r.slice()),
      n = q.n,
      w = formatWord(q.mask);
    const flip = ([r, c]) => {
      M[r][c] ^= 1;
    };
    if (code.tl_mix) {
      const r = random(5);
      for (let i = 8; i < n - 8; i++) {
        M[6][i] = r() < 0.5 ? 1 : 0;
        M[i][6] = r() < 0.5 ? 1 : 0;
      }
    }
    if (code.tl_solid) for (let i = 8; i < n - 8; i++) M[6][i] = M[i][6] = 1;
    const line = {};
    {
      const r = random(6);
      for (let i = 8; i < n - 8; i++) {
        line[i] = code.tl_solid ? 1 : code.tl_mix ? +(r() < 0.5) : +(i % 2 === 0);
        line[i + n] = code.tl_solid ? 1 : code.tl_mix ? +(r() < 0.5) : +(i % 2 === 0);
      }
    } // the dotted lines where a small marker on them is missing
    if (code.tl_mix || code.tl_solid)
      for (const [a, b] of q.align)
        if (a === 6 || b === 6) for (let r = -2; r < 3; r++) for (let c = -2; c < 3; c++) M[a + r][b + c] = q.M[a + r][b + c];
    if (code.fmt_a || code.fmt_b) {
      const f = farWord(15, FMT_ALL, 5, 3);
      q.fmt.forEach((p, i) => {
        const [r, c] = p[code.fmt_a ? 0 : 1];
        M[r][c] = (f >> i) & 1;
      });
    }
    if (code.fmt_wrong)
      for (const k of [0, 1])
        shuffled(q.fmt, 11 + k)
          .slice(0, LV.fmt_wrong[code.fmt_wrong - 1])
          .forEach(p => flip(p[k]));
    if (code.fmt_lie) {
      const f = formatWord((q.mask + 3) % 8);
      q.fmt.forEach((p, i) => {
        const [r, c] = p[0];
        M[r][c] = (f >> i) & 1;
      });
    }
    if (code.size_a || code.size_both) {
      const f = farWord(18, SIZE_ALL, 5, 4);
      q.size.forEach((p, i) =>
        p.slice(0, code.size_both ? 2 : 1).forEach(([r, c]) => {
          M[r][c] = (f >> i) & 1;
        }),
      );
    }
    if (code.size_lie) {
      const f = sizeWord(v + 1);
      q.size.forEach((p, i) =>
        p.forEach(([r, c]) => {
          M[r][c] = (f >> i) & 1;
        }),
      );
    }
    if (code.darkpoint) M[n - 8][8] = 0;
    const wrong = code.void ? q.repair + 8 : code.damage ? LV.damage[code.damage - 1] : 0; // whole bytes, the same number in every block
    if (wrong)
      for (let b = 0; b < q.blocks; b++)
        shuffled(
          q.blockOf.map((x, i) => i).filter(i => q.blockOf[i] === b),
          21 + b,
        )
          .slice(0, wrong)
          .forEach(i => {
            for (let j = 0; j < 8; j++) flip(q.cells[8 * i + j]);
          });
    if (code.strip) {
      const at = [
        [0, 0],
        [0, n - 7],
        [n - 7, 0],
      ];
      at.forEach(([a, b], m) => {
        const s = [];
        for (let r = -1; r < 8; r++)
          for (let c = -1; c < 8; c++)
            if (a + r >= 0 && b + c >= 0 && a + r < n && b + c < n && q.K[a + r][b + c] === 'strip') s.push([a + r, b + c]);
        shuffled(s, 31 + m)
          .slice(0, Math.max(2, Math.round(LV.strip[code.strip - 1] * s.length)))
          .forEach(([r, c]) => {
            M[r][c] = 1;
          });
      });
    }
    return { ...q, M, line, wrong, formatWord: w };
  }

  /* ---------- drawing ---------- */
  const grey = ratio => {
    const y = 1.05 / ratio - 0.05,
      s = y <= 0.0031308 ? 12.92 * y : 1.055 * y ** (1 / 2.4) - 0.055,
      g = Math.round(255 * s);
    return `rgb(${g},${g},${g})`;
  };
  /* opt.px = whole device pixels per point of the base grid. Returns {svg, size (device pixels), px, n, text} */
  function draw(code, text, opt) {
    const base = opt.px,
      q = points(code, text),
      n = q.n,
      side = STAGE * base;
    let px = base;
    if (code.small) px = Math.max(1, Math.round(base * LV.small[code.small - 1]));
    if (code.grid) px = Math.max(1, Math.round((base * 45) / n));
    const off = Math.floor((side - n * px) / 2),
      mid = side / 2;
    let DARK = '#000000',
      LIGHT = '#ffffff';
    if (code.contrast) DARK = grey(LV.contrast[code.contrast - 1]);
    if (code.colour) {
      DARK = 'rgb(230,70,70)';
      LIGHT = 'rgb(0,180,110)';
    }
    if (code.invert) [DARK, LIGHT] = [LIGHT, DARK];
    const MIDDLE = 'rgb(128,128,128)',
      f = x => +x.toFixed(2);
    const angle = code.turn ? (45 * Math.PI) / 180 : 0,
      tilt = code.tilt ? (LV.tilt[code.tilt - 1] * Math.PI) / 180 : 0;
    function T(x, y) {
      if (code.mirror) x = n - x;
      let X = off + x * px,
        Y = off + y * px;
      if (angle) {
        const a = X - mid,
          b = Y - mid;
        X = mid + a * Math.cos(angle) - b * Math.sin(angle);
        Y = mid + a * Math.sin(angle) + b * Math.cos(angle);
      }
      if (tilt) {
        const a = X - mid,
          b = Y - mid,
          d = 1 + (b * Math.sin(tilt)) / (3 * 45 * base);
        X = mid + a / d;
        Y = mid + (b * Math.cos(tilt)) / d;
      }
      return f(X) + ' ' + f(Y);
    }
    const layers = [],
      soft = angle || tilt ? 0.04 : 0; // a hair of overlap hides seams when lines are not on whole pixels
    const add = (fill, d) => {
      const l = layers[layers.length - 1];
      if (l && l.fill === fill) l.d += d;
      else layers.push({ fill, d });
    };
    const poly = (fill, p) => add(fill, 'M' + p.map(([x, y]) => T(x, y)).join('L') + 'Z');
    const box = (fill, x, y, w, h) =>
      poly(fill, [
        [x, y],
        [x + w, y],
        [x + w, y + h],
        [x, y + h],
      ]);
    const dot = (fill, x, y, d) =>
      poly(
        fill,
        Array.from({ length: 24 }, (_, i) => [x + (d / 2) * Math.cos((TAU * i) / 24), y + (d / 2) * Math.sin((TAU * i) / 24)]),
      );
    const rows = (fill, want) => {
      for (let r = 0; r < n; r++)
        for (let c = 0; c < n;) {
          if (!want(r, c)) {
            c++;
            continue;
          }
          let e = c;
          while (e < n && want(r, e)) e++;
          box(fill, c, r, e - c + soft, 1 + soft);
          c = e;
        }
    };

    /* surroundings: the code sits on its own ground. Quiet zone tests are dark outside the border. */
    if (code.quiet) {
      box(DARK, -8, -8, n + 16, n + 16);
      const b = LV.quiet[code.quiet - 1];
      box(LIGHT, -b, -b, n + 2 * b, n + 2 * b);
    } else box(LIGHT, -8, -8, n + 16, n + 16);

    const keep = (r, c) => q.K[r][c] === 'finder' || q.K[r][c] === 'strip' || q.K[r][c] === 'align',
      isPoint = (r, c) => !keep(r, c);
    if (code.pt_dark) {
      const d = LV.pt_dark[code.pt_dark - 1];
      each(
        (r, c) => dot(DARK, c + 0.5, r + 0.5, d),
        (r, c) => isPoint(r, c) && q.M[r][c],
      );
    } else if (code.pt_light) {
      const d = LV.pt_light[code.pt_light - 1];
      rows(DARK, isPoint);
      each(
        (r, c) => dot(LIGHT, c + 0.5, r + 0.5, d),
        (r, c) => isPoint(r, c) && !q.M[r][c],
      );
    } else if (code.pt_grey) {
      rows(MIDDLE, isPoint);
      each(
        (r, c) => dot(LIGHT, c + 0.5, r + 0.5, 0.5),
        (r, c) => isPoint(r, c) && !q.M[r][c],
      );
      each(
        (r, c) => dot(DARK, c + 0.5, r + 0.5, 0.5),
        (r, c) => isPoint(r, c) && q.M[r][c],
      );
    } else if (code.pt_shift) {
      const d = LV.pt_shift[code.pt_shift - 1],
        rnd = random(41);
      each(
        (r, c) => {
          const a = TAU * rnd();
          dot(DARK, c + 0.5 + d * Math.cos(a), r + 0.5 + d * Math.sin(a), 0.8);
        },
        (r, c) => isPoint(r, c) && q.M[r][c],
      );
    } else rows(DARK, (r, c) => isPoint(r, c) && q.M[r][c]);
    function each(what, want) {
      for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) if (want(r, c)) what(r, c);
    }
    if (code.strip) rows(DARK, (r, c) => q.K[r][c] === 'strip' && q.M[r][c]);

    /* small markers */
    for (const [a, b] of q.align) {
      const last = a === q.n - 7 && b === q.n - 7,
        x = b + 0.5,
        y = a + 0.5;
      const gone = last ? code.am_br : code.am_others,
        solid = code.am_fill && !last;
      if (gone || solid) {
        // left out or painted over, but a dotted line through it goes on
        if (solid) box(DARK, x - 2.5, y - 2.5, 5, 5);
        for (let i = -2; i < 3; i++) {
          if (a === 6) box(q.line[b + i] ? DARK : LIGHT, b + i, 6, 1, 1);
          if (b === 6) box(q.line[a + i + n] ? DARK : LIGHT, 6, a + i, 1, 1);
        }
        continue;
      }
      box(DARK, x - 2.5, y - 2.5, 5, 5);
      box(LIGHT, x - 1.5, y - 1.5, 3, 3);
      const d = code.am_dotsmall ? LV.am_dotsmall[code.am_dotsmall - 1] : code.am_dotbig ? LV.am_dotbig[code.am_dotbig - 1] : 1;
      box(DARK, x - d / 2, y - d / 2, d, d);
    }

    /* corner markers */
    const three = [
      [3.5, 3.5, 1, 1, 0],
      [n - 3.5, 3.5, -1, 1, 0],
      [3.5, n - 3.5, 1, -1, 1],
    ];
    const name = Object.keys(CORNER).find(k => code[k]);
    three.forEach(([cx, cy, sx, sy, down], m) => {
      let s = name ? CORNER[name] : ['square', 'square', 'square'];
      if (code.cm_mix)
        s = [
          ['circle', 'circle', 'circle'],
          ['leaf', 'leaf', 'leaf'],
          ['octagon', 'octagon', 'octagon'],
        ][m];
      const k = (code.cm_thin ? LV.cm_thin[code.cm_thin - 1] : code.cm_bold ? LV.cm_bold[code.cm_bold - 1] : 7) / 7;
      const core = 3 * k * 1,
        cw = code.cm_small ? LV.cm_small[code.cm_small - 1] : code.cm_large ? LV.cm_large[code.cm_large - 1] : core;
      const shape = (fill, which, half) =>
        poly(
          fill,
          SHAPE[which].map(([x, y]) => [cx + sx * half * x, cy + sy * half * y]),
        );
      if (code.cm_dots || code.cm_dots24) {
        const N = code.cm_dots ? 16 : 24;
        for (let i = 0; i < N; i++) {
          let x, y;
          if (N === 16) {
            x = 3 * Math.cos((TAU * i) / 16);
            y = 3 * Math.sin((TAU * i) / 16);
          } else {
            const g = (i / 6) | 0,
              t = (i % 6) - 3;
            [x, y] = [
              [t, -3],
              [3, t],
              [-t, 3],
              [-3, -t],
            ][g];
          }
          dot(DARK, cx + x, cy + y, N === 16 ? 1 : 0.85);
        }
        shape(DARK, 'circle', 1.5);
        return;
      }
      shape(DARK, s[0], 3.5 * k);
      shape(LIGHT, s[1], 2.5 * k);
      shape(DARK, s[2], cw / 2);
      if (code.cm_hole) dot(LIGHT, cx, cy, 1);
      if (code.cm_gap) {
        if (down) box(LIGHT, cx - 0.5, cy - 3.6, 1, 1.2);
        else box(LIGHT, cx + (sx > 0 ? 2.4 : -3.6), cy - 0.5, 1.2, 1);
      }
      if (code.cm_gapcorner) box(LIGHT, cx + (sx > 0 ? 2.2 : -3.5), cy + (sy > 0 ? 2.2 : -3.5), 1.3, 1.3);
    });
    const body = layers.map(l => `<path fill="${l.fill}" d="${l.d}"/>`).join('');
    const view = opt.crop ? crop(opt.crop) : [0, 0, side, side];
    function crop([x, y, w]) {
      return [off + x * px, off + y * px, w * px, w * px];
    }
    return {
      svg: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${view.join(' ')}"${opt.crop ? '' : ` width="${side}" height="${side}"`}><rect x="${view[0]}" y="${view[1]}" width="${view[2]}" height="${view[3]}" fill="#ffffff"/>${body}</svg>`,
      layers,
      size: side,
      px,
      n,
      text,
      version: q.v,
    };
  }
  /* levels that whole pixels cannot show faithfully at this size (more than 10 % off their label) */
  function unfit(base) {
    const o = [];
    LV.small.forEach((s, i) => {
      if (Math.abs(Math.round(base * s) / base / s - 1) > 0.1) o.push('small' + (i + 1));
    });
    LV.grid.forEach((v, i) => {
      const w = (base * 45) / (17 + 4 * v);
      if (Math.abs(Math.round(w) / w - 1) > 0.1) o.push('grid' + (i + 1));
    });
    return o;
  }
  const api = { STAGE, LV, unfit, draw, points, encode, random, shuffled, FMT_ALL, SIZE_ALL, weight, formatWord, sizeWord };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Codes = api;
})(typeof self !== 'undefined' ? self : this);
