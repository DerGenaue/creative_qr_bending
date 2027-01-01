/* Decides what to show next and what the answers mean. Pure functions of the list of answers, so undo and reload are trivial.
   An answer: {kind: 'test' | 'control' | 'void', code: {feature: level}, r: 'yes' | 'no' | 'unsure'}.

   Two separate pictures are kept:
   - the REPORT starts from "nothing known" for every question. Only answers move it. All conclusions come from here.
   - the GUESS knows how seven open-source libraries behave (priors.js), plus two made-up readers (easy-going, strict) for everything unlike them.
     It is used only to predict how likely a code is to be read, which decides the order. It never enters a conclusion. */
(function (root) {
  'use strict';
  const node = typeof module !== 'undefined' && module.exports;
  const Codes = node ? require('./codes.js') : root.Codes,
    PRIOR = node ? require('./priors.js') : root.Priors;

  /* id, group, weight (how much it matters for design), slots (two changes in one slot cannot be combined), title, wording per level, alone = never combined */
  const Q = [];
  const add = (group, id, w, slots, title, levels, o = {}) =>
    Q.push({ id, group, w, slots: slots.split(' '), title, levels, ...o });
  let g = 'Corner markers';
  add(g, 'cm_circle', 3, 'corner', 'Round corner markers', ['round']);
  add(g, 'cm_mix', 2, 'corner', 'Three different corner shapes in one code', ['round, leaf and octagon']);
  add(g, 'cm_dots', 2, 'corner', 'Ring made of 16 touching dots', ['ring of dots']);
  add(g, 'cm_dots24', 1, 'corner', 'Square ring made of 24 separate dots', ['separate dots']);
  add(g, 'cm_soft', 1, 'corner', 'Square with soft corners', ['soft corners']);
  add(g, 'cm_leaf', 1, 'corner', 'Leaf shape', ['leaf']);
  add(g, 'cm_octagon', 1, 'corner', 'Octagon', ['octagon']);
  add(g, 'cm_roundcore', 1.5, 'corner', 'Square ring, round centre', ['round centre']);
  add(g, 'cm_squarecore', 1, 'corner', 'Round ring, square centre', ['square centre']);
  add(g, 'cm_heart', 1.5, 'corner', 'Heart as the centre', ['heart']);
  add(g, 'cm_starcore', 1, 'corner', 'Star as the centre', ['star centre']);
  add(g, 'cm_diamond', 1, 'corner', 'Diamond', ['diamond']);
  add(g, 'cm_hexagon', 1, 'corner', 'Hexagon, a little narrower one way', ['hexagon']);
  add(g, 'cm_flower', 1, 'corner', 'Flower with 6 petals', ['flower']);
  add(g, 'cm_star', .7, 'corner', 'Star with 5 points', ['star']);
  add(g, 'cm_hole', 1.5, 'corner', 'Light hole in the centre', ['hole, 1 point wide']);
  add(g, 'cm_gap', 1.5, 'corner', 'Gap in the ring, facing the next marker', ['gap, 1 point wide']);
  add(g, 'cm_gapcorner', 1, 'corner', 'Gap in the ring, at a corner', ['gap at a corner']);
  add(g, 'cm_thin', 1.5, 'corner', 'Markers drawn too narrow (normal: 7 points)', ['6.8 wide', '6.6 wide', '6.3 wide', '5.9 wide'], { alone: 1 });
  add(g, 'cm_bold', 1.5, 'corner', 'Markers drawn too wide (normal: 7 points)', ['7.2 wide', '7.4 wide', '7.7 wide', '8.2 wide'], { alone: 1 });
  add(g, 'cm_small', 1, 'corner', 'Smaller centre (normal: 3 points)', ['2.6 wide', '2.2 wide', '1.8 wide'], { alone: 1 });
  add(g, 'cm_large', 1, 'corner', 'Larger centre (normal: 3 points)', ['3.4 wide', '3.8 wide', '4.2 wide'], { alone: 1 });
  g = 'Space around the markers';
  add(g, 'quiet', 3, 'quiet', 'Quiet zone around the code (normal: 4 points)', ['3 points', '2 points', '1 point', 'no border']);
  add(g, 'strip', 2, 'corner', 'Dark points in the strip around the corner markers', ['a tenth dark', 'a quarter dark', 'half dark', 'all dark']);
  g = 'Small markers';
  add(g, 'am_others', 3, 'amo', 'All small markers missing except the bottom-right one', ['missing']);
  add(g, 'am_br', 3, 'amb', 'Bottom-right small marker missing', ['missing']);
  add(g, 'x_baretilt', 2, '', 'All small markers missing, code tilted', ['missing, tilted by 30 degrees'], { from: { am_others: 1, am_br: 1, tilt: 1 } });
  add(g, 'am_fill', 1.5, 'amo', 'Small markers painted solid dark (bottom-right one kept)', ['solid dark']);
  add(g, 'am_dotsmall', 2, 'amo amb', 'Smaller dot in the small markers (normal: 1 point)', ['0.8 wide', '0.6 wide', '0.4 wide'], { alone: 1 });
  add(g, 'am_dotbig', 1, 'amo amb', 'Larger dot in the small markers (normal: 1 point)', ['1.25 wide', '1.6 wide', '2.2 wide'], { alone: 1 });
  g = 'Dotted lines';
  add(g, 'tl_mix', 3, 'tl', 'Dotted lines drawn over at random', ['drawn over']);
  add(g, 'tl_solid', 1.5, 'tl', 'Dotted lines painted solid dark', ['solid dark']);
  g = 'Format and size information';
  add(g, 'fmt_a', 2.5, 'fmt', 'Format information: top-left copy destroyed', ['destroyed']);
  add(g, 'fmt_b', 1.5, 'fmt', 'Format information: other copy destroyed', ['destroyed']);
  add(g, 'fmt_wrong', 1, 'fmt', 'Format information: wrong points in both copies', ['1 wrong', '2 wrong', '3 wrong']);
  add(g, 'fmt_lie', 1, 'fmt', 'Format information: one copy says something else', ['copies disagree']);
  add(g, 'size_a', 1.5, 'size', 'Size information: one copy destroyed', ['destroyed']);
  add(g, 'size_both', 1, 'size', 'Size information: both copies destroyed', ['destroyed']);
  add(g, 'size_lie', .7, 'size', 'Size information: states a wrong size', ['wrong size']);
  add(g, 'darkpoint', .7, 'dp', 'The always-dark point made light', ['light']);
  g = 'The points';
  add(g, 'pt_dark', 3, 'data', 'Small dark dots on light', ['0.8 wide', '0.6 wide', '0.45 wide', '0.3 wide']);
  add(g, 'pt_light', 2.5, 'data', 'Small light dots on dark', ['0.8 wide', '0.6 wide', '0.45 wide', '0.3 wide']);
  add(g, 'pt_shift', 1.5, 'data', 'Dots pushed off their place', ['a push of 0.15 points', 'a push of 0.25 points', 'a push of 0.35 points'], { alone: 1 });
  add(g, 'pt_grey', 1, 'data', 'Small dots on a mid grey ground', ['grey ground'], { alone: 1 });
  add(g, 'damage', 2.5, 'data', 'Damage, as a share of what the code can repair', ['30 %', '60 %', '80 %', '100 %']);
  g = 'Colour and light';
  add(g, 'invert', 3, 'inv', 'Inverted: light code on dark', ['inverted']);
  add(g, 'contrast', 2, 'col', 'Low contrast', ['3 : 1', '2 : 1', '1.5 : 1', '1.25 : 1'], { alone: 1 });
  add(g, 'colour', .5, 'col', 'Red on green, equally bright', ['equal brightness'], { alone: 1 });
  g = 'Size and angle';
  add(g, 'turn', 1, 'geo', 'Code turned by 45 degrees', ['turned']);
  add(g, 'x_roundturn', 1.5, '', 'Round corner markers on a turned code', ['round and turned'], { from: { cm_circle: 1, turn: 1 } });
  add(g, 'tilt', 1, 'geo', 'Code tilted backwards', ['30 degrees', '45 degrees', '55 degrees'], { alone: 1 });
  add(g, 'mirror', .7, 'mir', 'Mirror image', ['mirrored']);
  add(g, 'small', 1, 'geo data corner amo amb', 'Code shown smaller', ['70 % of the size', '50 % of the size', '35 % of the size'], { alone: 1 });
  add(g, 'grid', 2, 'geo data corner amo amb size', 'More points in the same space (normal: 45 per side)', ['69 per side', '97 per side', '125 per side'], { alone: 1 });
  const BY = Object.fromEntries(
    Q.map((q, i) => {
      q.i = i;
      return [q.id, q];
    }),
  );
  const MAIN = Q.filter(q => q.w >= 2.5);
  const NAMES = {
    'zxing-cpp': 'zxing-cpp, used in many newer Android apps',
    'zxing-java': 'ZXing, used in many older Android apps',
    'zxing-java, inverted too': 'ZXing, used in many older Android apps, with inverted codes switched on',
    jsqr: 'jsQR, used on websites',
    zbar: 'zbar, used in older apps and on Linux',
    wechat: 'the open-source WeChat scanner',
    opencv: "OpenCV's QR reader",
    quirc: 'quirc, used in small devices',
  };

  const HIT = 0.9,
    SLIP = 0.03,
    EXTRA = 0.92; // a readable code is read; an unreadable one is marked as read; every further change in one code costs a little
  const keyOf = c =>
    Object.keys(c)
      .sort()
      .map(k => k + c[k])
      .join(' ') || 'plain';
  /* the features a code tests, including the two that only appear in combination */
  function features(code) {
    const c = { ...code };
    for (const q of Q) if (q.from && Object.entries(q.from).every(([k, l]) => (c[k] || 0) >= l)) c[q.id] = 1;
    return Object.entries(c)
      .filter(([k]) => BY[k])
      .map(([k, l]) => [BY[k].i, l]);
  }

  /* ---- which answers can be trusted ---- */
  /* A failed plain code means the set-up was bad, so the misses before it say little. A read stays a read: the link was seen.
   final = the person has stopped; misses after the last good plain code were never checked. */
  /* What is slow depends on the app: compared with its own usual time for a plain code. */
  function pace(answers) {
    const t = answers
        .filter(a => a.kind === 'control' && a.r === 'yes' && a.ms)
        .map(a => a.ms)
        .sort((a, b) => a - b),
      usual = t.length ? t[(t.length - 1) >> 1] : 0;
    const late = answers.map(a => a.r === 'yes' && !!(a.slow || (usual && a.ms > 2 * usual && a.ms > usual + 2500)));
    const later = answers.filter((a, i) => i && a.kind === 'control' && a.r === 'yes' && a.ms).map(a => a.ms),
      longest = later.length ? Math.max(...later) : 0; // the very first one includes finding the code
    return { usual, late, longest };
  }
  function trust(answers, final) {
    const w = answers.map(() => 1),
      low = (j, no, yes) => {
        w[j] = Math.min(w[j], answers[j].r === 'yes' ? yes : no);
      };
    let since = [];
    answers.forEach((a, i) => {
      if (a.kind === 'test') since.push(i);
      else if (a.kind === 'control' && a.r === 'yes') since = [];
      else if (a.kind === 'control' && a.r === 'no') since.forEach(j => low(j, 0.1, 0.9));
      else if (a.kind === 'void' && a.r === 'yes') {
        let n = 0;
        for (let j = i - 1; j >= 0 && n < 8; j--)
          if (answers[j].kind === 'test' && answers[j].r === 'yes') {
            low(j, 1, 0.4);
            n++;
          }
      }
    });
    /* a read that took unusually long says less, and so does a miss given up before this app's slowest plain code */
    const p = pace(answers);
    answers.forEach((a, j) => {
      if (a.kind === 'test') low(j, a.ms && a.ms < p.longest ? 0.7 : 1, p.late[j] ? 0.6 : 1);
    });
    if (final) since.forEach(j => low(j, 0.3, 1));
    /* the last impossible code was "read": believe no read until a later one is rejected */
    const voids = answers.filter(a => a.kind === 'void');
    if (voids.length && voids[voids.length - 1].r === 'yes')
      answers.forEach((a, j) => {
        if (a.kind === 'test') low(j, 1, 0.1);
      });
    return w;
  }

  /* ---- sampling readers that fit the answers ---- */
  const FLAT = Q.map(q => q.levels.map((_, l) => 1 - (l + 1) / (q.levels.length + 1))); // chance to cope with level l+1, nothing known
  const clip = (x, a, b) => Math.min(b, Math.max(a, x));
  PRIOR['zxing-java, inverted too'] = { ...PRIOR['zxing-java'], invert: [1] }; // a setting many apps switch on
  function families(leaveOut) {
    const F = [];
    const known = Object.keys(PRIOR).filter(k => !(leaveOut || []).some(o => k.startsWith(o)));
    for (const k of known)
      F.push({
        name: k,
        w: (0.55 / 7) * (k.startsWith('zxing-java') ? 0.5 : 1),
        p: Q.map(q => {
          let last = 0.94;
          return q.levels.map((_, l) => {
            const m = (PRIOR[k][q.id] || [])[l];
            return (last = Math.min(last, clip(m == null ? 0.5 : m, 0.08, 0.94)));
          });
        }),
      });
    F.push(
      { name: 'easy', w: 0.25, p: Q.map(q => q.levels.map((_, l) => 0.85 - (0.5 * l) / q.levels.length)) },
      { name: 'strict', w: 0.2, p: Q.map(q => q.levels.map((_, l) => 0.45 - (0.35 * l) / q.levels.length)) },
    );
    return F;
  }
  const flat = [{ name: 'flat', w: 1, p: FLAT }];
  function sample(answers, weights, F, N, seed, m) {
    const rnd = Codes.random(seed),
      use = [];
    answers.forEach((a, i) => {
      if (a.kind === 'test' && a.r !== 'unsure') {
        const f = features(a.code),
          s = m.hit * m.extra ** (f.length - 1),
          w = weights[i];
        const y = a.r === 'yes',
          lk = p => {
            const v = y ? p : 1 - p;
            return Math.log(w * v + (1 - w) * 0.5);
          };
        use.push({ f, ok: lk(s), bad: lk(SLIP) });
      }
    });
    const on = Q.map(() => []);
    use.forEach((u, a) => u.f.forEach(([q, l]) => on[q].push([a, l])));
    const pmf = F.map(f =>
      f.p.map(p => {
        const k = p.length,
          o = new Float64Array(k + 1);
        for (let t = 0; t <= k; t++) o[t] = Math.max(1e-6, (t ? p[t - 1] : 1) - (t < k ? p[t] : 0));
        return o;
      }),
    );
    const SWEEPS = 14,
      KEEP = 4,
      nQ = Q.length,
      X = Array.from({ length: nQ }, () => new Uint8Array(N * KEEP)),
      fam = new Uint8Array(N * KEEP),
      marg = Q.map(q => new Float64Array(q.levels.length + 1));
    const draw = p => {
      let s = 0;
      for (const v of p) s += v;
      let u = rnd() * s;
      for (let i = 0; i < p.length; i++) if ((u -= p[i]) <= 0) return i;
      return p.length - 1;
    };
    const FW = F.map(f => f.w),
      x = new Uint8Array(nQ),
      bad = new Int16Array(use.length),
      buf = Q.map(q => new Float64Array(q.levels.length + 1));
    for (let n = 0; n < N; n++) {
      let f = draw(FW);
      for (let q = 0; q < nQ; q++) x[q] = draw(pmf[f][q]);
      use.forEach((u, a) => {
        bad[a] = 0;
        for (const [q, l] of u.f) if (x[q] < l) bad[a]++;
      });
      for (let s = 0; s < SWEEPS; s++) {
        const keep = s - (SWEEPS - KEEP);
        for (let q = 0; q < nQ; q++) {
          const pr = pmf[f][q],
            b = buf[q],
            list = on[q];
          let mx = -1e9;
          for (let t = 0; t < pr.length; t++) {
            let v = Math.log(pr[t]);
            for (const [a, l] of list) v += bad[a] - (x[q] < l ? 1 : 0) > 0 || t < l ? use[a].bad : use[a].ok;
            b[t] = v;
            if (v > mx) mx = v;
          }
          let sum = 0;
          for (let t = 0; t < b.length; t++) sum += b[t] = Math.exp(b[t] - mx);
          if (keep >= 0) for (let t = 0; t < b.length; t++) marg[q][t] += b[t] / sum;
          const t = draw(b);
          for (const [a, l] of list) bad[a] += (t < l ? 1 : 0) - (x[q] < l ? 1 : 0);
          x[q] = t;
          if (keep >= 0) X[q][n * KEEP + keep] = t;
        }
        if (F.length > 1) {
          const lp = F.map((h, i) => {
              let v = Math.log(h.w);
              for (let q = 0; q < nQ; q++) if (on[q].length) v += Math.log(pmf[i][q][x[q]]);
              return v;
            }),
            mx = Math.max(...lp);
          f = draw(lp.map(v => Math.exp(v - mx)));
          for (let q = 0; q < nQ; q++) if (!on[q].length) x[q] = draw(pmf[f][q]);
        }
        if (keep >= 0) fam[n * KEEP + keep] = f;
      }
    }
    marg.forEach(m => {
      for (let t = 0; t < m.length; t++) m[t] /= N * KEEP;
    });
    return { X, fam, marg, n: N * KEEP, F };
  }

  /* ---- conclusions ---- */
  const HI = 0.88,
    LO = 0.12;
  const entropy = p => {
    let h = 0;
    for (const v of p) if (v > 1e-9) h -= v * Math.log2(v);
    return h;
  };
  function conclude(q, pmf, answers, w, m) {
    const K = q.levels.length,
      P = [];
    let s = 0;
    for (let t = K; t >= 1; t--) {
      s += pmf[t];
      P[t - 1] = Math.min(1, s);
    } // P[l] = chance to cope with level l+1
    const own = answers.filter(
      (a, i) => a.kind === 'test' && a.r !== 'unsure' && w[i] > 0.35 && features(a.code).some(([i]) => i === q.i),
    );
    let good = 0,
      bad = K + 1;
    P.forEach((p, l) => {
      if (p >= HI) good = l + 1;
      if (p <= LO && l + 1 < bad) bad = l + 1;
    });
    /* "Cannot do without" needs a failure of this change on its own, for main questions two. A failed combination only raises a suspicion. */
    const alone = own.filter(a => keyOf(a.code) === (q.from ? keyOf(q.from) : keyOf({ [q.id]: a.code[q.id] })));
    const fails = alone.filter(a => a.r === 'no' && (q.from ? 1 : a.code[q.id]) <= bad).length,
      suspect = bad <= K && fails < (m.shaky ? 3 : q.w >= 2.5 ? 2 : 1) ? bad : 0;
    if (suspect) bad = K + 1;
    const tested = answers.some(a => a.kind === 'test' && a.r !== 'unsure' && features(a.code).some(([i]) => i === q.i));
    let status = 'open',
      sure = 0;
    if (own.length) {
      if (good === K) {
        status = 'free';
        sure = P[K - 1];
      } else if (bad === 1) {
        status = 'needed';
        sure = 1 - P[0];
      } else if (good && bad === good + 1) {
        status = 'limit';
        sure = Math.min(P[good - 1], 1 - P[bad - 1]);
      } else if (good || bad <= K) status = 'partly';
    }
    /* the same change, sometimes read and sometimes not: count it instead of deciding */
    const at = a => (features(a.code).find(([i]) => i === q.i) || [0, 0])[1];
    let mixed = null;
    /* a failed combination counts too, once the change has failed alone and all other parts of the code were read elsewhere without trouble */
    const blamed = own.filter(
      a =>
        a.r === 'no' &&
        !alone.includes(a) &&
        Object.entries(a.code).every(
          ([k, l]) => k === q.id || (q.from && q.from[k]) || m.fluent.some(b => (b.code[k] || 0) >= l && !b.code[q.id]),
        ),
    );
    for (let l = 1; l <= K; l++) {
      const lone = alone.filter(a => a.r === 'no' && at(a) === l).length,
        no = lone + (lone ? blamed.filter(a => at(a) === l).length : 0),
        ys = own.filter(a => a.r === 'yes' && at(a) >= l),
        late = ys.filter(a => m.late.has(a)).length,
        yes = ys.length;
      const share = no / (no + yes - 0.5 * late),
        all = no + yes;
      if (lone && yes && share >= 0.3 && (all < 5 || yes / all >= 0.3)) mixed = { level: l, yes, all, late };
    }
    if (mixed) {
      if (good >= mixed.level) good = mixed.level - 1;
      status = mixed.all >= 4 && !good ? 'unreliable' : 'partly';
    }
    const reads = own.filter(a => a.r === 'yes' && at(a) >= (good || 1)).length,
      count =
        status === 'free'
          ? reads
          : status === 'needed'
            ? fails
            : status === 'limit'
              ? Math.min(reads, fails)
              : mixed
                ? mixed.all
                : 0;
    if (m.shaky && status !== 'unreliable' && count < 3 && status !== 'open') status = 'partly';
    const slowOnly = status === 'open' && own.length > 0 && own.every(a => a.r === 'yes' && m.late.has(a));
    return {
      id: q.id,
      slowOnly,
      status,
      sure,
      good,
      bad: Math.min(bad, K + 1),
      P,
      tested,
      mixed,
      suspect,
      fails,
      reads,
      count,
      checked: status === 'unreliable' || count >= 2,
      tries: own.length,
    };
  }
  const clash = (a, b) => a.slots.some(s => s && b.slots.includes(s));
  function compatible(code, q) {
    if (q.alone || q.from) return false;
    for (const k in code) {
      const o = BY[k];
      if (o.alone || clash(o, q) || (code[k] && k === q.id)) return false;
    }
    return true;
  }

  /* ---- the next code ---- */
  function choose(answers, rep, gue, results, skip, m) {
    const tests = answers.filter(a => a.kind === 'test'),
      lately = new Set(tests.slice(-4).map(a => keyOf(a.code))),
      times = {},
      unsure = {};
    tests.forEach(a => {
      const k = keyOf(a.code);
      times[k] = (times[k] || 0) + 1;
      if (a.r === 'unsure') unsure[k] = (unsure[k] || 0) + 1;
    });
    const linked = new Set();
    tests.slice(-25).forEach(a => {
      if (a.r === 'no') {
        const f = features(a.code);
        if (f.length > 1) f.forEach(([q]) => linked.add(q));
      }
    });
    const H0 = Q.map((q, i) => entropy(rep.marg[i])),
      scale = Q.map(q => ((q.w * (q.w >= 2.5 ? 1.5 : 1)) / Math.log2(q.levels.length + 1)) * (q.levels.length > 1 ? 1.25 : 1));
    const pass = (S, f) => {
      const s = m.hit * m.extra ** (f.length - 1),
        o = new Float64Array(S.n);
      for (let i = 0; i < S.n; i++) {
        let ok = 1;
        for (const [q, l] of f)
          if (S.X[q][i] < l) {
            ok = 0;
            break;
          }
        o[i] = ok ? s : SLIP;
      }
      return o;
    };
    const score = code => {
      const f = features(code),
        g = pass(gue, f),
        r = pass(rep, f);
      let pg = 0,
        pr = 0;
      for (let i = 0; i < g.length; i++) pg += g[i];
      pg /= g.length;
      for (let i = 0; i < r.length; i++) pr += r[i];
      pr /= r.length;
      const S = new Set(f.map(x => x[0]));
      if (f.some(x => linked.has(x[0]))) linked.forEach(q => S.add(q));
      let gain = 0;
      for (const q of S) {
        const k = Q[q].levels.length + 1,
          y = new Float64Array(k),
          n = new Float64Array(k),
          x = rep.X[q];
        for (let i = 0; i < r.length; i++) {
          y[x[i]] += r[i];
          n[x[i]] += 1 - r[i];
        }
        const sy = pr * r.length,
          sn = r.length - sy;
        for (let t = 0; t < k; t++) {
          y[t] /= sy;
          n[t] /= sn;
        }
        gain += scale[q] * (entropy(rep.marg[q]) - pg * entropy(y) - (1 - pg) * entropy(n));
      }
      const key = Object.keys(code),
        only = key.length === 1 && BY[key[0]],
        z = only && results[only.i];
      if (only && (z.suspect === code[only.id] || (z.mixed && z.mixed.all < 5 && z.mixed.level === code[only.id])))
        gain += 0.5 * scale[only.i]; // settle a suspicion or a contradiction
      for (const [q, l] of f) {
        const z = results[q];
        if (Q[q].w >= 2.5 && z.good && z.reads === 1 && l >= z.good) gain += 0.15 * scale[q];
      } // see the important ones read twice
      return (gain / (2.5 + 3 * pg + 9 * (1 - pg))) * (1 - 0.12 * Math.max(0, Object.keys(code).length - 4)); // knowledge per second
    };
    const fine = code => {
      const k = keyOf(code);
      return !skip.includes(k) && !lately.has(k) && (times[k] || 0) < 6 && (unsure[k] || 0) < 2;
    };
    const single = [];
    for (const q of Q) {
      if (q.from) {
        single.push({ code: { ...q.from } });
        continue;
      }
      q.levels.forEach((_, l) => single.push({ code: { [q.id]: l + 1 } }));
    }
    single.forEach(s => {
      s.v = score(s.code);
    });
    single.sort((a, b) => b.v - a.v);
    let best = null;
    const offer = (code, v) => {
      if (fine(code) && (!best || v > best.v)) best = { code, v };
    };
    single.forEach(s => offer(s.code, s.v));
    const parts = single.filter(s => Object.keys(s.code).length === 1 && !BY[Object.keys(s.code)[0]].alone).slice(0, 45);
    if (!m.alone)
      for (const start of parts.slice(0, 7)) {
        let code = start.code,
          v = start.v;
        for (let step = 0; step < 6; step++) {
          let up = null;
          for (const p of parts) {
            const k = Object.keys(p.code)[0];
            if (!compatible(code, BY[k])) continue;
            const c = { ...code, ...p.code },
              w = score(c);
            if (w > v && (!up || w > up.v)) up = { c, v: w };
          }
          if (!up) break;
          code = up.c;
          v = up.v;
          offer(code, v);
        }
      }
    /* now and then a code that was read is shown once more, to see whether the reader and the person stay the same */
    const past = {};
    answers.forEach((a, j) => {
      if (a.kind === 'test') {
        const k = keyOf(a.code);
        (past[k] = past[k] || { code: a.code, all: 0, yes: 0, at: j }).all++;
        past[k].at = j;
        if (a.r === 'yes') past[k].yes++;
      }
    });
    let ago = 0;
    for (let j = tests.length - 1; j >= 0 && !tests.slice(0, j).some(b => keyOf(b.code) === keyOf(tests[j].code)); j--) ago++;
    if (ago >= (m.shaky ? 4 : 12)) {
      const once = Object.values(past)
        .filter(x => x.all === 1 && x.yes === 1 && fine(x.code))
        .map(x => ({ ...x, v: score(x.code) }))
        .sort((a, b) => b.v - a.v)[0];
      if (once) return { kind: 'test', code: once.code, value: once.v };
    }
    return best && { kind: 'test', code: best.code, value: best.v };
  }
  function due(answers) {
    // plain codes and the impossible one, slipped in between
    const n = answers.length,
      last = answers[n - 1];
    if (!n || (last.kind === 'control' && last.r !== 'yes')) return 'control';
    let tests = 0,
      fails = 0,
      streak = true,
      voidAgo = 0,
      sawVoid = false,
      confirmed = false;
    for (let i = n - 1; i >= 0; i--) {
      const a = answers[i];
      if (a.kind === 'control') break;
      if (a.kind === 'test') {
        tests++;
        if (streak && a.r === 'no') fails++;
        else streak = false;
      } else streak = false;
    }
    answers.forEach((a, i) => {
      if (a.kind === 'control' && a.r === 'yes' && i && answers[i - 1].r === 'no') confirmed = true;
    });
    for (let i = n - 1; i >= 0; i--) {
      if (answers[i].kind === 'void') {
        sawVoid = true;
        break;
      }
      if (answers[i].kind === 'test') voidAgo++;
    }
    if (fails >= (confirmed ? 4 : 3) || tests >= 9) return 'control';
    const voids = answers.filter(a => a.kind === 'void'),
      wrong = voids.length && voids[voids.length - 1].r === 'yes';
    if (voidAgo >= (wrong ? 4 : sawVoid ? 25 : 5) && last.r === 'yes') return 'void';
    return null;
  }
  /* How well does each known reader explain the answers? Every distinct code counts once, however often it was shown. */
  function likeness(answers, w, F) {
    const by = {};
    answers.forEach((a, i) => {
      if (a.kind === 'test' && a.r !== 'unsure') {
        const k = keyOf(a.code),
          o = (by[k] = by[k] || { f: features(a.code), yes: 0, no: 0 });
        o[a.r === 'yes' ? 'yes' : 'no'] += w[i];
      }
    });
    const L = F.map(h => {
      let v = Math.log(h.w);
      for (const o of Object.values(by)) {
        let p = 1;
        for (const [q, l] of o.f) p *= h.p[q][l - 1];
        p = SLIP + (0.97 - SLIP) * p;
        const n = o.yes + o.no;
        v += (o.yes * Math.log(p) + o.no * Math.log(1 - p)) / Math.max(1, n);
      }
      return v;
    });
    /* and, taken alone: how many of the different codes went as this reader would do it? */
    const fit = {};
    F.forEach(h => {
      let ok = 0,
        all = 0;
      for (const o of Object.values(by)) {
        if (o.yes && o.no) continue;
        let p = 1;
        for (const [q, l] of o.f) p *= h.p[q][l - 1];
        if (p > 0.3 && p < 0.6) continue;
        all++;
        if (p >= 0.6 === o.yes > 0) ok++;
      }
      fit[h.name] = [ok, all];
    });
    const mx = Math.max(...L),
      e = L.map(v => Math.exp(v - mx)),
      s = e.reduce((a, b) => a + b),
      out = {};
    F.forEach((h, i) => {
      out[h.name] = e[i] / s;
    });
    return { share: out, fit };
  }
  function think(answers, opt = {}) {
    const N = opt.n || 350,
      w = trust(answers, opt.final),
      seed = (opt.seed || 1) * 7919 + answers.length;
    const m = { hit: HIT, extra: EXTRA, shaky: false, alone: false },
      speed = pace(answers);
    m.late = new Set(answers.filter((a, i) => speed.late[i]));
    m.fluent = answers.filter((a, i) => a.kind === 'test' && a.r === 'yes' && !speed.late[i]);
    let rep = sample(answers, w, flat, N, seed, m),
      results = Q.map((q, i) => conclude(q, rep.marg[i], answers, w, m));
    /* Two things the simple picture gets wrong are looked for in the answers: a reader that changes its mind, and changes that work alone but not together. */
    const tests = answers.filter((a, i) => a.kind === 'test' && w[i] > 0.35),
      got = tests.filter(a => a.r === 'yes');
    /* Every answer whose code should be read, because the same code, or one with even more changes, was read at another time: how many of them say "not read"? */
    const again = tests.filter(a => got.some(b => b !== a && Object.entries(a.code).every(([k, l]) => (b.code[k] || 0) >= l))),
      flips = again.filter(a => a.r === 'no').length;
    if (flips >= 2 && 1.5 * flips - 0.49 * (again.length - flips) > 2.4) {
      m.shaky = true;
      m.hit = 0.6;
    }
    const read = new Set(
      answers.flatMap((a, i) =>
        a.kind === 'test' && a.r === 'yes' && w[i] > 0.35 && Object.keys(a.code).length === 1
          ? Object.entries(a.code).flatMap(([k, l]) => Array.from({ length: l }, (_, j) => k + (j + 1)))
          : [],
      ),
    );
    if (
      answers.filter(
        a =>
          a.kind === 'test' &&
          a.r === 'no' &&
          Object.keys(a.code).length > 1 &&
          features(a.code).length === Object.keys(a.code).length &&
          Object.entries(a.code).every(([k, l]) => read.has(k + l)),
      ).length >= 3
    ) {
      m.alone = true;
      m.extra = 0.5;
    }
    if (m.shaky || m.alone) {
      rep = sample(answers, w, flat, N, seed, m);
      results = Q.map((q, i) => conclude(q, rep.marg[i], answers, w, m));
    }
    const voids = answers.filter(a => a.kind === 'void'),
      fooledBy = voids.filter(a => a.r === 'yes').length,
      fooled = fooledBy > 1 && fooledBy > voids.length / 2;
    if (fooled)
      results.forEach(r => {
        r.status = 'open';
        r.good = 0;
        r.mixed = null;
      });
    const gue = sample(answers, w, families(opt.leaveOut), N, seed + 1, m);
    const alike = likeness(answers, w, gue.F),
      fams = alike.share;
    const settled = r => r.status === 'free' || r.status === 'needed' || r.status === 'limit' || r.status === 'unreliable';
    const mainLeft = MAIN.filter(q => !settled(results[q.i])).length;
    let H = 0,
      T = 0;
    Q.forEach((q, i) => {
      const m = Math.log2(q.levels.length + 1);
      T += q.w;
      H += q.w * Math.min(1, entropy(rep.marg[i]) / m);
    });
    const out = {
      results,
      trust: w,
      families: fams,
      fit: alike.fit,
      mainLeft,
      mainTotal: MAIN.length,
      settled: results.filter(settled).length,
      total: Q.length,
      known: 1 - H / T,
      checked: MAIN.filter(q => settled(results[q.i]) && results[q.i].checked).length,
      fooled,
      shaky: m.shaky,
      usual: speed.usual,
      longest: speed.longest,
      late: m.late,
      alone: m.alone,
      again: [flips, again.length],
      wavering: flips >= 3 && flips >= 0.2 * again.length,
    };
    out.done = out.checked === MAIN.length && !fooled && !m.shaky && !out.wavering;
    if (!opt.noNext) {
      const d = opt.control ? 'control' : due(answers);
      out.next = d
        ? { kind: d, code: d === 'void' ? { void: 1 } : {} }
        : (opt.follow && opt.follow.length && { kind: 'test', code: opt.follow[0], follow: true }) ||
          choose(answers, rep, gue, results, opt.skip || [], m) || { kind: 'end', code: {} };
    }
    return out;
  }
  /* A short follow-up: the single changes that best tell apart the readers still in question, and those that other tests of the same phone answered clearly while this one did not. */
  function follow(answers, others = [], count = 10, skip = []) {
    const T = think(answers, { noNext: true, final: true }),
      F = families(),
      soft = F.map(f => Math.max(1e-6, T.families[f.name]) ** 0.3),
      total = soft.reduce((a, b) => a + b),
      post = soft.map(x => x / total), // never quite sure which reader it is
      O = others.map(a => think(a, { noNext: true, final: true })),
      list = [];
    for (const q of Q)
      if (!q.from)
        q.levels.forEach((_, i) => {
          const l = i + 1,
            code = { [q.id]: l },
            r = T.results[q.i],
            mine = answers.filter(a => a.kind === 'test' && a.r !== 'unsure' && a.code[q.id]),
            yes = mine.filter(a => a.r === 'yes' && a.code[q.id] >= l && !T.late.has(a)).length,
            no = mine.filter(a => a.r === 'no' && keyOf(a.code) === keyOf(code)).length;
          if (
            skip.includes(keyOf(code)) ||
            ((yes || no) && !(yes && no) && yes + 2 * no >= 2) ||
            yes + no >= 6 ||
            (no && r.bad <= l && !yes && no > 1)
          )
            return;
          const known = q.levels.some(
            (_, j) =>
              j < i &&
              mine.some(a => a.r === 'no' && keyOf(a.code) === q.id + (j + 1)) &&
              !mine.some(a => a.r === 'yes' && a.code[q.id] >= j + 1),
          );
          if (known) return; // a milder one already fails
          const p = F.map(f => f.p[q.i][i]),
            m = p.reduce((s, x, k) => s + x * post[k], 0),
            H = x => (x <= 0 || x >= 1 ? 0 : -(x * Math.log2(x) + (1 - x) * Math.log2(1 - x)));
          let v = H(m) - p.reduce((s, x, k) => s + post[k] * H(x), 0);
          if (
            O.some(t => {
              const z = t.results[q.i];
              return z.good >= l || z.bad <= l;
            })
          )
            v += 0.08;
          if (r.mixed && r.mixed.level === l) v += 0.12;
          if (no === 1 || yes === 1) v += 0.03;
          list.push({ code, v, id: q.id });
        });
    const seen = {};
    return list
      .sort((a, b) => b.v - a.v)
      .filter(x => (seen[x.id] = (seen[x.id] || 0) + 1) < 2)
      .slice(0, count)
      .map(x => x.code);
  }
  const api = { follow, Q, BY, MAIN, NAMES, think, features, keyOf, trust, compatible };
  if (node) module.exports = api;
  else root.Engine = api;
})(typeof self !== 'undefined' ? self : this);
