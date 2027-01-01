/* Turns tests into a CSV file with the same columns and the same wording as data/phone_live_codes.csv in this repo.
   Works in the browser (window.Csv) and in Node (module.exports). */
(function (root) {
  'use strict';
  const node = typeof module !== 'undefined' && module.exports;
  const Codes = node ? require('./codes.js') : root.Codes;

  const COLUMNS = [
    'run',
    'test',
    'app',
    'order',
    'code',
    'number_of_changes',
    'changes',
    'screen_pixels_per_point',
    'read',
    'speed',
    'ms',
  ];
  const KIND = { control: 'plain', test: 'changed', void: 'unreadable on purpose' };

  /* changes that are either there or not */
  const PLAIN = {
    cm_circle: 'corner markers round',
    cm_mix: 'corner markers in three different shapes (round, leaf, octagon)',
    cm_dots: 'corner marker ring of 16 touching dots',
    cm_dots24: 'corner marker ring of 24 separate dots, square',
    cm_soft: 'corner markers with soft corners',
    cm_leaf: 'corner markers leaf-shaped',
    cm_octagon: 'corner markers octagonal',
    cm_roundcore: 'corner markers square with round centre',
    cm_squarecore: 'corner markers round with square centre',
    cm_heart: 'corner marker centre a heart',
    cm_starcore: 'corner marker centre a star',
    cm_diamond: 'corner markers diamond-shaped',
    cm_hexagon: 'corner markers hexagonal (6.06 wide one way)',
    cm_flower: 'corner markers flower-shaped (6 petals)',
    cm_star: 'corner markers star-shaped (5 points)',
    cm_hole: 'light hole in the corner marker centre (1 point)',
    cm_gap: 'gap in the corner marker ring facing the next marker (1 point)',
    cm_gapcorner: 'gap in the corner marker ring at a corner (1.3 points)',
    am_others: 'small markers missing except bottom right',
    am_br: 'bottom-right small marker missing',
    am_fill: 'small markers solid dark except bottom right',
    tl_mix: 'dotted lines random',
    tl_solid: 'dotted lines solid dark',
    fmt_a: 'format information: top-left copy destroyed',
    fmt_b: 'format information: other copy destroyed',
    fmt_lie: 'format information: top-left copy states another mask',
    size_a: 'size information: one copy destroyed',
    size_both: 'size information: both copies destroyed',
    size_lie: 'size information: both copies state a wrong size',
    darkpoint: 'always-dark point light',
    pt_grey: 'points 0.5 wide on mid grey',
    invert: 'inverted',
    colour: 'red on green of equal brightness',
    turn: 'code turned 45 degrees',
    mirror: 'mirror image',
  };
  /* changes with levels: the name, and how the number from codes.js is written */
  const number = x => String(x), percent = x => Math.round(100 * x) + '%', points = x => x + (x === 1 ? ' point' : ' points');
  const LEVELS = {
    cm_thin: ['corner marker width (normal 7)', number],
    cm_bold: ['corner marker width (normal 7)', number],
    cm_small: ['corner marker centre width (normal 3)', number],
    cm_large: ['corner marker centre width (normal 3)', number],
    quiet: ['quiet zone on a dark page (normal 4)', points],
    strip: ['strip around the corner markers', x => ({ 0.1: 'a tenth dark', 0.25: 'a quarter dark', 0.5: 'half dark', 1: 'all dark' })[x]],
    am_dotsmall: ['small marker dot width (normal 1)', number],
    am_dotbig: ['small marker dot width (normal 1)', number],
    fmt_wrong: ['format information: wrong points in both copies', number],
    pt_dark: ['dark points as dots', number],
    pt_light: ['light points as dots', number],
    pt_shift: ['points 0.8 wide, pushed off centre', points],
    damage: ['damaged bytes, share of what can be repaired', x => percent(x / 10)],      // 10 bytes per block can be repaired
    contrast: ['contrast', x => x + ':1'],
    small: ['code shown smaller', percent],
    grid: ['points per side (normal 45)', x => number(17 + 4 * x)],
    tilt: ['code tilted back', x => x + ' degrees'],
  };
  function change(id, level) {
    if (PLAIN[id]) return PLAIN[id];
    const [name, write] = LEVELS[id];
    return name + ' = ' + write(Codes.LV[id][level - 1]);
  }
  const cell = x => (/[",\r\n]/.test(x) ? '"' + String(x).replace(/"/g, '""') + '"' : String(x));

  /* One row per answer. "Not sure" is neither read nor not read, so it gets no row. Its number in "order" stays free. */
  function rows(run, place) {
    return run.answers.flatMap((a, i) => {
      if (a.r === 'unsure') return [];
      const changes =
          a.kind === 'test'
            ? Object.keys(a.code)
                .sort()
                .map(id => change(id, a.code[id]))
            : [],
        read = a.r === 'yes';
      return [
        [
          place,
          'adaptive test',
          run.phone.app,
          i + 1,
          KIND[a.kind],
          changes.length,
          changes.join(' + '),
          a.px,
          read ? 'yes' : 'no',
          read ? (a.slow ? 'takes a while' : 'at once') : '',
          a.ms ?? '',
        ],
      ];
    });
  }
  const write = runs => [COLUMNS, ...runs.flatMap((run, i) => rows(run, i + 1))].map(r => r.map(cell).join(',') + '\n').join('');

  const api = { COLUMNS, change, write };
  if (node) module.exports = api;
  else root.Csv = api;
})(typeof self !== 'undefined' ? self : this);
