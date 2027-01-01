/* The page itself: form, showing codes, answers, live result, saving. Codes come from codes.js, decisions from engine.js, the CSV file from csv.js. */
{
  const $ = id => document.getElementById(id),
    KEY = 'qr-scanner-test';
  const esc = s => String(s).replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
  const E = Engine,
    C = Codes;
  /* one storage key per test, so that two tabs cannot erase each other */
  let store = { form: {}, runs: {}, last: null },
    localOk = true;
  const TAB = Math.random().toString(36).slice(2);
  function readLocal() {
    try {
      const m = JSON.parse(localStorage.getItem(KEY) || '{}');
      store.form = m.form || store.form;
      store.last = m.last || store.last;
      for (let i = 0; i < localStorage.length; i++) {
        const k = localStorage.key(i);
        if (k.startsWith(KEY + ':')) {
          const r = JSON.parse(localStorage.getItem(k));
          if (!run || r.id !== run.id) store.runs[r.id] = r;
        }
      }
    } catch (e) {
      localOk = false;
    }
  }
  let run = null,
    view = null,
    thought = null,
    shown = null,
    phase = 'idle',
    timers = [],
    frame = 0;
  readLocal();

  /* ---------- saving: only in this browser, after every answer ---------- */
  const stored = id => {
    try {
      return JSON.parse(localStorage.getItem(KEY + ':' + id));
    } catch (e) {
      return null;
    }
  };
  /* never replace a newer copy that another tab has written */
  function keepLocal(r) {
    try {
      localStorage.setItem(KEY, JSON.stringify({ form: store.form, last: store.last }));
      if (r) {
        const o = stored(r.id);
        if (!o || !(o.changed > (r.changed || 0))) localStorage.setItem(KEY + ':' + r.id, JSON.stringify(r));
      }
      localOk = true;
    } catch (e) {
      localOk = false;
    }
  }
  function stamp(r) {
    r.changed = Math.max(Date.now(), (r.changed || 0) + 1);
    keepLocal(r);
    tell();
  }
  addEventListener('storage', e => {
    // the same test was opened in another tab: this one lets go
    if (!run || e.key !== KEY + ':' + run.id || !e.newValue) return;
    const r = JSON.parse(e.newValue);
    if (r.tab === TAB || !r.tab) return;
    if (view !== 'run') {
      run = store.runs[r.id] = r;
      return;
    }
    calm();
    phase = 'idle';
    store.runs[r.id] = r;
    run = null;
    startView();
    $('resume').hidden = false;
    $('resume').innerHTML = '<b>This test went on in another tab.</b> Please go on there.';
  });
  function tell() {
    const t = localOk
      ? 'Your answers are kept in this browser.'
      : 'This browser does not keep your answers. Please download the results before you close the page.';
    for (const id of ['save', 'save2'])
      if ($(id)) {
        $(id).textContent = t;
        $(id).className = localOk ? '' : 'bad';
      }
    $('save0').textContent = 'Nothing is sent anywhere. ' + t;
  }

  /* ---------- small helpers ---------- */
  const show = name => {
    view = name;
    for (const v of ['start', 'run', 'sum']) $(v).hidden = v !== name;
    scrollTo(0, 0);
  };
  const later = (f, ms) => timers.push(setTimeout(f, ms));
  const calm = () => {
    timers.forEach(clearTimeout);
    timers = [];
    cancelAnimationFrame(frame);
  };
  function freshId() {
    const L = 'abcdefghjkmnpqrstuvwxyz',
      D = '23456789',
      used = new Set(run.answers.map(a => a.id));
    let s;
    do s = L[(Math.random() * 23) | 0] + D[(Math.random() * 8) | 0] + D[(Math.random() * 8) | 0];
    while (used.has(s) || (shown && shown.id === s));
    return s;
  }
  const dpr = () => window.devicePixelRatio || 1;
  function room() {
    const wide = innerWidth > 860;
    return wide ? Math.min(innerWidth - 28 - 380, innerHeight - 28) : Math.min(innerWidth, innerHeight - 40);
  } // CSS pixels for the white square
  const largest = () => Math.max(2, Math.floor((room() * dpr()) / C.STAGE));
  const usual = () => Math.max(2, Math.min(largest(), Math.round(6 * dpr())));

  /* ---------- start ---------- */
  const FIELDS = ['model', 'os', 'app', 'note'];
  function fillForm() {
    FIELDS.forEach(k => {
      $('f-' + k).value = store.form[k] || '';
    });
    $('f-wait').checked = !!store.form.wait;
    $('f-limit').value = store.form.limit || 8;
  }
  $('form').addEventListener('input', () => {
    FIELDS.forEach(k => {
      store.form[k] = $('f-' + k).value.trim();
    });
    store.form.wait = $('f-wait').checked;
    store.form.limit = +$('f-limit').value;
    keepLocal();
  });
  $('form').addEventListener('submit', e => {
    e.preventDefault();
    const f = store.form;
    if (!f.model || !f.app) {
      $('formmsg').hidden = false;
      $('formmsg').textContent = f.model ? 'Please fill in which app you scan with.' : 'Please fill in the phone model.';
      $(f.model ? 'f-app' : 'f-model').focus();
      return;
    }
    $('formmsg').hidden = true;
    begin();
  });
  function begin() {
    const f = store.form,
      id = new Date().toISOString().slice(0, 10) + '-' + Math.random().toString(36).slice(2, 8);
    run = {
      id,
      started: new Date().toISOString(),
      phone: { model: f.model, os: f.os || '', app: f.app, note: f.note || '' },
      screen: { w: screen.width, h: screen.height, dpr: dpr() },
      px: usual(),
      limit: f.limit || 8,
      wait: !!f.wait,
      seed: (Math.random() * 1e6) | 0,
      finished: false,
      answers: [],
    };
    store.runs[id] = run;
    store.last = id;
    keepLocal(run);
    enter(false);
  }
  function startView() {
    calm();
    run = null;
    readLocal();
    fillForm();
    const r = store.runs[store.last],
      box = $('resume');
    if (r && r.answers.length && Date.now() - r.changed < 864e5) {
      box.hidden = false;
      box.innerHTML = `<p><b>${r.finished ? 'Your last test' : 'A test is still open'}:</b> ${esc(r.phone.model)}, ${esc(r.phone.app)}, ${r.answers.length} codes so far.</p><div class="row" style="margin-top:10px"><button class="main" id="go-on">Continue</button><button id="see">See its results</button></div>`;
      $('go-on').onclick = () => {
        run = stored(r.id) || r;
        store.runs[run.id] = run;
        if (run.finished) plan();
        enter(true);
      };
      $('see').onclick = () => {
        run = stored(r.id) || r;
        summary();
      };
    } else box.hidden = true;
    $('sum').innerHTML = '';
    $('past').innerHTML = overview();
    wire($('past'));
    show('start');
    tell();
  }

  /* ---------- running ---------- */
  let forceControl = false,
    lastAt = 0,
    closing = false;
  function enter(resumed) {
    const o = stored(run.id);
    if (o && o.changed > (run.changed || 0)) run = store.runs[run.id] = o;
    run.finished = false;
    run.tab = TAB;
    closing = false;
    if (run.changed) stamp(run);
    else keepLocal(run);
    forceControl = resumed;
    shown = null;
    lastAt = 0;
    show('run');
    thought = null;
    next();
  }
  /* follow-up codes that are still to come: those shown since "Continue" are done */
  function todo() {
    const f = run.follow;
    if (!f) return [];
    const done = new Set(
      run.answers
        .slice(f.from)
        .filter(a => a.kind === 'test')
        .map(a => E.keyOf(a.code)),
    );
    return f.codes.filter(c => !done.has(E.keyOf(c)));
  }
  function plan() {
    if (todo().length) return;
    if (run.answers.filter(a => a.kind === 'test').length < 20) {
      delete run.follow;
      return;
    }
    const P = run.phone;
    run.follow = {
      from: run.answers.length,
      codes: E.follow(
        run.answers,
        tests()
          .filter(r => r !== run && r.id !== run.id && r.phone.model === P.model && r.answers.length > 15)
          .map(r => r.answers),
        10,
        C.unfit(run.px),
      ),
    };
  }
  function think(final) {
    thought = E.think(run.answers, { follow: todo(), seed: run.seed, control: forceControl, skip: C.unfit(run.px), final });
    return thought;
  }
  function next(note) {
    if (typeof note !== 'string') note = '';
    calm();
    phase = 'gap';
    $('help').hidden = true;
    $('ask').hidden = false;
    buttons(false);
    const first = !run.answers.length,
      before = shown;
    $('code').innerHTML = '';
    $('blank').hidden = false;
    $('sizes').hidden = true;
    $('bar').firstChild.style.width = 0;
    $('hint').className = '';
    $('hint').textContent = '';
    if (before) $('id').innerHTML = '<i>next code</i>';
    else $('id').innerHTML = '<i>one moment</i>';
    $('q').textContent = 'Get ready';
    if (!closing) $('b-stop').textContent = 'Stop and see results';
    box();
    $('blanktext').innerHTML = first
      ? ''
      : `<div><b style="font-size:21px">${note || 'Blank for a moment'}</b><br><span class="soft">The next code comes by itself.<br>Old link gone? Keep pointing here.<br>Still there? Point away for a moment.</span></div>`;
    const t0 = Date.now();
    later(() => {
      if (lastAt && Date.now() - lastAt > 180000) forceControl = true;
      think();
      live();
      const plan = closing === 'void' ? { kind: 'void', code: { void: 1 } } : thought.next;
      if (plan.kind === 'end') {
        summary(true);
        return;
      }
      const go = () => reveal(plan);
      if (run.wait && before) {
        $('blanktext').innerHTML =
          (note ? `<p style="margin-bottom:10px"><b>${note}</b></p>` : '') +
          '<p style="margin-bottom:12px">Go back to the camera in the app. Then:</p><button class="main" id="go" style="min-height:60px;font-size:19px">Show the next code</button><p class="soft keys" style="margin-top:8px">or press the space bar</p>';
        $('go').onclick = go;
        phase = 'wait';
      } else later(go, Math.max(0, (first ? 300 : 1800) - (Date.now() - t0)));
    }, 60);
  }
  function box() {
    const s = (C.STAGE * run.px) / dpr();
    $('stage').style.width = $('stage').style.height = s + 'px';
    $('stage').style.margin = innerWidth > 860 ? '0' : '0 auto';
  }
  function paint() {
    box();
    const d = C.draw(shown.code, 'https://' + shown.id + '.example.com', { px: run.px }),
      s = d.size / dpr(),
      el = $('code');
    shown.drawn = d;
    const cv = document.createElement('canvas');
    cv.width = cv.height = d.size;
    cv.style.width = cv.style.height = s + 'px';
    const pen = cv.getContext('2d');
    pen.fillStyle = '#fff';
    pen.fillRect(0, 0, d.size, d.size);
    for (const l of d.layers) {
      pen.fillStyle = l.fill;
      pen.fill(new Path2D(l.d));
    }
    el.replaceChildren(cv);
    el.style.left = el.style.top = '0px';
    const r = cv.getBoundingClientRect(),
      off = v => (Math.round(v * dpr()) - v * dpr()) / dpr();
    el.style.left = off(r.left) + 'px';
    el.style.top = off(r.top + scrollY) + 'px'; // onto whole device pixels
  }
  function reveal(plan) {
    if (!fits()) return tooSmall();
    calm();
    shown = { id: freshId(), kind: plan.kind, code: plan.code };
    paint();
    $('blank').hidden = true;
    phase = 'ask';
    const first = !run.answers.some(a => a.kind === 'test');
    $('q').textContent = closing
      ? 'One last code, then your results. Does the phone show this link?'
      : 'Does the phone show this link?';
    $('id').innerHTML = `${shown.id}<i>.example.com</i>`;
    $('sizes').hidden = !(first && plan.kind === 'control');
    sizeText();
    patience = Math.max(run.limit, Math.min(15, Math.round((1.3 * thought.longest) / 1000)));
    shown.t0 = performance.now();
    shown.hidden = document.hidden;
    buttons(true);
    hint(0);
    tick();
    if (innerWidth <= 860) scrollTo(0, 0);
  }
  function hint(over) {
    const h = $('hint');
    h.className = over ? 'now' : '';
    h.textContent = over
      ? 'No link by now? Press "Does not read".'
      : 'Other first three characters? That is an old link. Keep waiting.';
    $('b-no').classList.toggle('push', !!over);
  }
  let patience = 8; // the chosen time, or longer when this app is slow with plain codes too
  function tick() {
    const s = (performance.now() - shown.t0) / 1000;
    $('bar').firstChild.style.width = Math.min(100, (100 * s) / patience) + '%';
    if (s >= patience) return hint(1);
    frame = requestAnimationFrame(tick);
  }
  function buttons(on) {
    for (const b of ['b-yes', 'b-slow', 'b-no', 'b-unsure']) $(b).disabled = !on;
    $('b-no').classList.remove('push');
    $('b-undo').disabled = !run.answers.length;
  }
  function answer(r, slow) {
    if (phase !== 'ask' || performance.now() - shown.t0 < 350) return; // too quick to be meant for this code
    if (r === 'no' && performance.now() - shown.t0 < 2000 && !shown.early) {
      shown.early = true;
      $('hint').className = 'now';
      $('hint').textContent = 'Already? Give the phone a few seconds. Then press again.';
      return;
    }
    const a = {
      n: run.answers.length + 1,
      id: shown.id,
      kind: shown.kind,
      code: shown.code,
      r,
      ms: shown.hidden ? null : Math.round(performance.now() - shown.t0),
      px: shown.drawn.px,
    };
    if (slow) a.slow = true;
    run.answers.push(a);
    forceControl = false;
    lastAt = Date.now();
    stamp(run);
    calm();
    const warn = oddity(a);
    if (closing) {
      summary(true);
      return;
    }
    if (a.kind === 'control' && r !== 'yes') help();
    else if (warn) warning(warn);
    else next();
  }
  function oddity(a) {
    if (a.kind === 'void' && a.r === 'yes' && run.answers.filter(x => x.kind === 'void' && x.r === 'yes').length > 1)
      return 'This is the second code that no scanner can read, and it was marked as read. So the page draws no conclusions for now. Please compare the first three characters with the yellow box each time.';
    if (a.kind === 'void' && a.r === 'yes')
      return 'No scanner can read that code. It was damaged on purpose, as a check. You probably saw an older link. Please compare the first three characters with the yellow box. Some of your last answers will be asked again, so the count goes down for a while.';
    return null;
  }
  function warning(t) {
    phase = 'help';
    blankOut();
    $('ask').hidden = true;
    const h = $('help');
    h.hidden = false;
    h.innerHTML = `<h2>Please check</h2><p style="margin:10px 0 14px">${esc(t)}</p><div class="row"><button class="main" id="h-undo">Undo that answer</button><button id="h-go">Go on</button><button id="h-stop">Stop</button></div>`;
    $('h-stop').onclick = () => summary(true);
    $('h-go').onclick = next;
    $('h-undo').onclick = undo;
    $('h-go').focus();
    think();
    live();
  }
  function blankOut() {
    $('code').innerHTML = '';
    $('blank').hidden = false;
    $('blanktext').textContent = '';
    $('sizes').hidden = true;
  }
  function help() {
    phase = 'help';
    blankOut();
    $('ask').hidden = true;
    think();
    live();
    const tests = run.answers.some(a => a.kind === 'test');
    let fails = 0;
    for (let i = run.answers.length - 1; i >= 0 && run.answers[i].kind === 'control' && run.answers[i].r !== 'yes'; i--) fails++;
    const h = $('help');
    h.hidden = false;
    h.innerHTML = `<h2>That was a plain code. It should have been read.</h2><p style="margin-top:10px">${tests ? 'So something has changed. The answers since the last plain code now count as doubtful.' : 'So first the set-up has to work.'} Please try this:</p>
  <ul><li>Hold the phone about 20 to 40 cm away. The whole code should be in view.</li><li>Tap the code on the phone's screen, so that the camera focuses on it.</li><li>Turn this screen's brightness up. Avoid reflections.</li><li>Wipe the camera lens.</li><li>Check that the app is still looking for codes. Close any old link.</li></ul>
  ${tests ? '' : '<div class="row"><button id="h-s">Make the code smaller</button><button id="h-l">Make it larger</button></div>'}
  ${fails >= 3 ? `<p style="margin-top:12px"><b>Still nothing?</b> Try the phone's normal camera app. Some apps do not read links at all.</p>` : ''}
  <div class="row" style="margin-top:14px"><button class="main" id="h-go">Try the plain code again</button><button id="h-undo">I pressed wrong, it was read</button><button id="h-stop">Stop</button></div>`;
    $('h-go').onclick = next;
    $('h-undo').onclick = () => {
      const a = run.answers[run.answers.length - 1];
      a.r = 'yes';
      a.corrected = true;
      stamp(run);
      next();
    };
    $('h-stop').onclick = () => summary(true);
    if (!tests) {
      $('h-s').onclick = () => {
        size(-1);
        next();
      };
      $('h-l').onclick = () => {
        size(1);
        next();
      };
    }
    if (!tests) $('h-l').disabled = run.px >= largest();
    $('h-go').focus();
    if (innerWidth <= 860) h.scrollIntoView();
  }
  function undo() {
    if (!run.answers.length || phase === 'gap') return;
    const gone = run.answers.pop();
    forceControl = gone.kind === 'control';
    stamp(run);
    next(gone.kind === 'control' ? 'Last answer removed. The plain code comes again.' : 'Last answer removed.');
  }
  function size(by) {
    const step = Math.max(1, Math.round(dpr()));
    run.px = Math.min(largest(), Math.max(Math.min(6, largest()), run.px + by * step));
    if (phase === 'ask') {
      paint();
      shown.t0 = performance.now();
      calm();
      hint(0);
      tick();
    }
    sizeText();
  }
  function sizeText() {
    $('larger').disabled = run.px >= largest();
    $('smaller').disabled = run.px <= 6;
  }
  $('smaller').onclick = () => size(-1);
  $('larger').onclick = () => size(1);
  $('b-yes').onclick = () => answer('yes');
  $('b-slow').onclick = () => answer('yes', true);
  $('b-no').onclick = () => answer('no');
  $('b-unsure').onclick = () => answer('unsure');
  $('b-undo').onclick = undo;
  $('b-stop').onclick = stop;
  /* before the results, one last plain code, so that the last misses count */
  function stop() {
    const A = run.answers;
    let miss = 0;
    for (let i = A.length - 1; i >= 0 && A[i].kind !== 'control'; i--) if (A[i].r === 'no') miss++;
    const trap = !miss && A.length > 3 && !A.some(a => a.kind === 'void'); // no miss at all so far: one code that nobody can read
    if (closing || (!miss && !trap) || phase === 'help') return summary(true);
    closing = trap ? 'void' : 'control';
    forceControl = !trap;
    $('b-stop').textContent = 'Skip, show the results';
    next('One last code, then your results. It checks your last answers.');
  }
  const fits = () => (C.STAGE * run.px) / dpr() <= Math.min(innerWidth, innerHeight) + 1;
  function tooSmall() {
    calm();
    phase = 'small';
    blankOut();
    buttons(false);
    $('b-undo').disabled = true;
    $('blanktext').innerHTML =
      '<b>Please make this window larger.</b><br>The code does not fit. If it cannot be larger, stop and start a new test.';
  }
  addEventListener('keydown', e => {
    if (view !== 'run' || e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
    const k = e.key.toLowerCase();
    if (phase === 'wait' && k === ' ') {
      e.preventDefault();
      $('go').click();
      return;
    }
    const f = {
      r: () => answer('yes'),
      y: () => answer('yes'),
      w: () => answer('yes', true),
      arrowright: () => answer('yes'),
      n: () => answer('no'),
      arrowleft: () => answer('no'),
      s: () => answer('unsure'),
      u: undo,
      backspace: undo,
    }[k];
    if (f) {
      e.preventDefault();
      f();
    }
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden && shown) shown.hidden = true;
  });
  let resizing;
  addEventListener('resize', () => {
    clearTimeout(resizing);
    resizing = setTimeout(() => {
      if (view !== 'run' || !run) return;
      if (!run.answers.some(a => a.kind === 'test')) run.px = Math.min(run.px, largest());
      if (phase !== 'help' && !fits()) tooSmall();
      else if (phase === 'small') next();
      else if (phase === 'ask') paint();
      else box();
    }, 150);
  });

  /* ---------- what the answers mean, in words ---------- */
  function pill(r, q) {
    const t = {
      free: 'Can read it',
      needed: r.count < 2 ? 'Failed once' : 'Cannot read it',
      limit: 'Up to a limit',
      unreliable: 'Only sometimes',
      partly: 'Partly known',
      open: r.tested ? 'Not clear yet' : 'Not tested',
    }[r.status];
    return `<span class="pill ${r.status}">${t}</span>`;
  }
  const sureness = r => (r.count < 2 ? 'fairly sure, after one try' : r.sure >= 0.97 && !thought.wavering ? 'very sure' : 'sure');
  /* every read of a code with this change (as far as it still reads) took a while */
  function slowly(r, q, A, late) {
    if (!r.good) return false;
    const own = A.filter(
        a => a.kind === 'test' && a.r === 'yes' && (q.from ? Object.keys(q.from).every(k => a.code[k]) : a.code[q.id] >= r.good),
      ),
      lone = own.filter(a => Object.keys(a.code).length === (q.from ? Object.keys(q.from).length : 1)),
      use = lone.length ? lone : own;
    return use.length > 0 && use.every(a => late.has(a));
  }
  function words(r, q) {
    const L = q.levels,
      K = L.length;
    let t;
    if (r.mixed)
      return (
        `Read ${r.mixed.yes} of ${r.mixed.all} times${K > 1 ? ' with ' + L[r.mixed.level - 1] + (r.mixed.level < K ? ' or more' : '') : ''}. ` +
        (r.mixed.late ? `${r.mixed.late === r.mixed.yes ? 'It' : 'Sometimes it'} took unusually long. ` : '') +
        (r.status === 'unreliable' ? 'Do not rely on it.' : r.good ? `Read with ${L[r.good - 1]}.` : 'One more check is needed.')
      );
    if (r.status === 'free') t = K > 1 ? `Still read with ${L[K - 1]}, the strongest we test. ` : 'Read. ';
    else if (r.status === 'needed') t = K > 1 ? `Already fails with ${L[0]}. ` : 'Not read. ';
    else if (r.status === 'limit') t = `Read with ${L[r.good - 1]}, not with ${L[r.bad - 1]}. `;
    else if (r.status === 'partly')
      t =
        (r.good ? `Read with ${L[r.good - 1]}. ` : '') +
        (r.bad <= K ? `Not read with ${L[r.bad - 1]}. ` : '') +
        (r.good || r.bad <= K ? 'The limit is still open. ' : '');
    else
      t = r.slowOnly
        ? 'Read, but it took unusually long. One more check is needed. '
        : r.suspect
          ? r.fails
            ? `Not read once${K > 1 ? ' with ' + L[r.suspect - 1] : ''}. One more check is needed. `
            : 'Perhaps a problem. Not yet tested on its own. '
          : r.tested
            ? 'Tested, but not clear yet. '
            : 'Not tested yet. ';
    if (slowly(r, q, run.answers, thought.late)) t += 'It took a while. ';
    if (r.status === 'partly' && r.suspect && r.fails) t += `Failed once with ${L[r.suspect - 1]}. `;
    return t + (['free', 'needed', 'limit'].includes(r.status) ? `We are ${sureness(r)}.` : '');
  }
  function like() {
    const f = thought.families,
      open = (f.easy || 0) + (f.strict || 0),
      top = Object.entries(f)
        .filter(([k]) => E.NAMES[k])
        .sort((a, b) => b[1] - a[1])[0],
      n = run.answers.filter(a => a.kind === 'test' && a.r !== 'unsure').length;
    if (n < 10) return 'It is too early to say which known scanner library it resembles.';
    const g = top && thought.fit[top[0]];
    if (!top || top[1] < 0.6 || open > 0.3 || g[0] < 0.9 * g[1])
      return (
        'So far it does not clearly match any of the seven open-source libraries we compared with.' +
        (top && n >= 20 && g[1]
          ? ` The closest is ${E.NAMES[top[0]]}: ${g[0]} of ${g[1]} different codes went as they do there.`
          : '')
      );
    return `So far it behaves most like ${E.NAMES[top[0]]}. ${g[0]} of ${g[1]} different codes went as they do there.`;
  }
  function live() {
    const T = thought,
      done = T.mainTotal - T.mainLeft,
      item = q => {
        const r = T.results[q.i];
        return `<div class="item"><b>${q.title}</b>${pill(r, q)}<p>${words(r, q)}</p></div>`;
      };
    const seen = q => T.results[q.i].status !== 'open',
      main = E.MAIN.filter(seen),
      rest = E.Q.filter(q => q.w < 2.5 && seen(q)),
      left = E.MAIN.filter(q => !seen(q)),
      half = E.MAIN.filter(q => T.results[q.i].status === 'partly').length,
      wait = E.MAIN.some(q => T.results[q.i].suspect),
      opened = [...document.querySelectorAll('#live details')].map(d => d.open);
    const f = run.follow,
      more = f ? todo().length : 0;
    $('live').innerHTML =
      (f && f.codes.length
        ? `<p class="note" style="margin:0 0 18px"><b>${more ? `Follow-up: ${f.codes.length - more} of ${f.codes.length} done.` : 'The follow-up is done. You can stop here.'}</b>${more ? ' These codes tell the most about this app.' : ''}</p>`
        : '') +
      `<h2>What we know so far</h2><div class="meter" role="img" aria-label="${done} of ${T.mainTotal} main questions answered"><b style="width:${(100 * done) / T.mainTotal}%"></b></div><p>${done} of ${T.mainTotal} main questions answered, ${T.checked} of them checked twice.${half ? ` ${half} more partly.` : ''} ${T.settled} of all ${T.total} questions.</p><p class="soft">${run.answers.length} ${run.answers.length === 1 ? 'answer' : 'answers'} saved.${wait ? ' A "Does not read" on a main question counts once it has been checked again.' : ''}</p>` +
      (T.shaky
        ? '<div class="stop" style="background:var(--limbg)"><b>The answers keep changing.</b><br>The same code is read once and not the next time. Hold the phone steady and at the same distance. We now ask everything more often.</div>'
        : '') +
      (T.wavering && !T.shaky
        ? '<p class="soft">Some codes were read once and not the next time. Please hold the phone steady.</p>'
        : '') +
      (T.done
        ? '<div class="stop"><b>You can stop here. The main questions are answered.</b><br>If you have time, go on. The details get better.</div>'
        : '') +
      main.map(item).join('') +
      (left.length
        ? `<details><summary>Not clear yet: ${left.length} main ${left.length > 1 ? 'questions' : 'question'}</summary><p class="soft">${left.map(q => q.title).join('. ')}.</p></details>`
        : '<details hidden></details>') +
      (rest.length
        ? `<details><summary>${rest.length} smaller ${rest.length > 1 ? 'questions' : 'question'}</summary>${rest.map(item).join('')}</details>`
        : '');
    if (run.answers.length > 12)
      $('live').insertAdjacentHTML('beforeend', `<p class="soft" style="margin-top:8px">${like()}</p>`);
    [...document.querySelectorAll('#live details')].forEach((d, i) => {
      d.open = !!opened[i];
    });
  }

  /* ---------- summary ---------- */
  const VIEWS = {
    corner: [-2, -2, 13],
    all: [-3, -3, 51],
    low: [30, 30, 16],
    left: [-2, 26, 20],
    dots: [5, 5, 14],
    right: [32, -2, 15],
  };
  function picture(q) {
    // only ever a cut-out, so that no scanner can read it by mistake
    const code = q.from ? { ...q.from } : { [q.id]: Math.min(q.levels.length, Math.max(1, q.levels.length - 1)) };
    delete code.small;
    delete code.turn;
    delete code.tilt;
    delete code.mirror;
    delete code.grid;
    const g = q.group,
      v = /^am_|x_bare/.test(q.id)
        ? 'low'
        : g === 'Dotted lines'
          ? 'dots'
          : /^size/.test(q.id)
            ? 'right'
            : q.id === 'darkpoint'
              ? 'left'
              : g === 'Corner markers' || g[0] === 'S' || g[0] === 'F'
                ? 'corner'
                : 'dots';
    return C.draw(code, 'https://k47.example.com', { px: 10, crop: VIEWS[v] }).svg.replace('<svg ', '<svg aria-hidden="true" ');
  }
  function facts() {
    const A = run.answers,
      T = thought,
      out = [],
      t = A.filter(a => a.kind === 'test'),
      ctl = A.filter(a => a.kind === 'control'),
      mid = a => (a.length ? a.slice().sort((x, y) => x - y)[a.length >> 1] : null),
      sec = ms => (ms / 1000).toFixed(1) + ' seconds';
    const base = mid(ctl.filter(a => a.r === 'yes' && a.ms).map(a => a.ms)),
      slow = t.filter(a => T.late.has(a));
    if (base) out.push(`A plain code took about ${sec(base)}, including your time to press the button.`);
    if (slow.length)
      out.push(`${slow.length} test ${slow.length > 1 ? 'codes' : 'code'} took much longer than usual for this app.`);
    if (T.shaky) out.push('The answers kept changing for the same code. Take all results here with care.');
    else if (T.wavering) out.push('Some codes were read once and not the next time. A few results may be wrong.');
    if (T.again[1] > 4)
      out.push(
        `${T.again[1]} answers could be checked against an earlier or later one. ${T.again[1] - T.again[0]} of them agreed.`,
      );
    if (T.alone) out.push('Several changes worked alone, but not together. Do not combine them.');
    if (T.fooled)
      out.unshift(
        'Codes that no scanner can read were marked as read, more than once. So this test gives no result yet. Please repeat it.',
      );
    let tail = 0;
    for (let i = A.length - 1; i >= 0 && A[i].kind !== 'control'; i--) if (A[i].r === 'no') tail++;
    if (tail)
      out.push(
        `The last ${tail} "Does not read" ${tail > 1 ? 'answers were' : 'answer was'} not checked with a plain code, so ${tail > 1 ? 'they count' : 'it counts'} for little.`,
      );
    const fail = ctl.filter(a => a.r === 'no').length;
    if (fail) out.push(`A plain code was not read ${fail} ${fail > 1 ? 'times' : 'time'}.`);
    const doubt = E.trust(A, false).filter(w => w < 0.5 || w === 0.9).length;
    if (doubt)
      out.push(
        `${doubt} answers count as doubtful, because the plain code near them was not read, or a code that nobody can read was marked as read.`,
      );
    const ok = id => T.results[E.BY[id].i],
      odd = t.filter(
        a => a.r === 'no' && Object.keys(a.code).length > 1 && Object.entries(a.code).every(([k, l]) => ok(k).good >= l),
      );
    if (odd.length)
      out.push(
        'Read one by one, but not together: ' +
          [
            ...new Set(
              odd.map(a =>
                Object.keys(a.code)
                  .map(k => E.BY[k].title.toLowerCase())
                  .join(' with '),
              ),
            ),
          ]
            .slice(0, 4)
            .map(esc)
            .join('; ') +
          '. Small losses add up.',
      );
    out.push(
      'For experts: ' +
        like() +
        (like().includes('most like') ? ' That is a likeness. It does not mean that the phone uses it.' : ''),
    );
    return out;
  }
  /* ---------- all tests side by side ---------- */
  const cache = {};
  const tests = () =>
    Object.values(store.runs)
      .filter(r => r.answers.length)
      .sort((a, b) => (a.started < b.started ? -1 : 1));
  const judged = r => {
    const k = r.changed + ':' + r.answers.length;
    if (!cache[r.id] || cache[r.id].k !== k)
      cache[r.id] = { k, T: E.think(r.answers, { seed: r.seed, noNext: true, final: true }) };
    return cache[r.id].T;
  };
  function brief(r, q, A, late) {
    const L = q.levels,
      K = L.length,
      slow = slowly(r, q, A, late) ? ', takes a while' : '';
    if (r.status === 'free') return 'reads' + (K > 1 ? ` (even ${L[K - 1]})` : '') + slow;
    if (r.status === 'limit') return `up to ${L[r.good - 1]}` + slow;
    if (r.status === 'needed') return r.count < 2 ? 'failed once' : 'does not read';
    if (r.mixed)
      return (
        (r.good ? `reads ${L[r.good - 1]}, ` : '') +
        `${K > 1 ? L[r.mixed.level - 1] + ' ' : ''}read only ${r.mixed.yes} of ${r.mixed.all} times`
      );
    if (r.status === 'partly')
      return [r.good ? `reads ${L[r.good - 1]}${slow}` : '', r.bad <= K ? `not ${L[r.bad - 1]}` : '', 'rest open']
        .filter(Boolean)
        .join(', ');
    return r.slowOnly ? 'read once, very slowly' : r.tested ? 'not clear' : '';
  }
  const heads = R =>
    R.map(r => {
      const same = R.filter(x => x.phone.app === r.phone.app && x.phone.model === r.phone.model);
      return r.phone.app + (same.length > 1 ? ` (${same.indexOf(r) + 1})` : '');
    });
  const phones = R => [...new Set(R.map(r => r.phone.model))];
  /* one CSV file per phone, because the file has a column for the app but none for the phone */
  function download(R, app) {
    const slug = s =>
        s
          .toLowerCase()
          .replace(/[^\p{L}\p{N}]+/gu, '-')
          .replace(/^-|-$/g, ''),
      a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([Csv.write(R)], { type: 'text/csv' }));
    a.download =
      ['scanner_test', slug(R[0].phone.model), slug(app || ''), R[0].started.slice(0, 10)].filter(Boolean).join('_') + '.csv';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  }
  const copyRow = R =>
    `<div class="row" style="margin-top:12px">${phones(R)
      .map(
        (m, i) =>
          `<button type="button" data-phone="${i}">${R.length > 1 ? 'Download all apps (CSV)' : 'Download results (CSV)'}${phones(R).length > 1 ? ': ' + esc(m) : ''}</button>`,
      )
      .join(
        '',
      )}<button id="all-copy" type="button">Copy a summary as text</button></div><p id="all-msg" role="status" class="soft" style="margin-top:8px"></p><textarea id="all-raw" readonly hidden aria-label="Summary as text"></textarea>`;
  function overview() {
    const R = tests();
    if (!R.length) return '';
    const J = R.map(judged),
      H = heads(R),
      row = q => {
        const c = J.map((T, i) => [T.results[q.i], brief(T.results[q.i], q, R[i].answers, T.late)]);
        return c.some(x => x[1] && x[1] !== 'not clear')
          ? `<tr><th scope="row">${q.title}</th>${c.map(x => `<td class="${x[0].status}">${x[1] || '<span class="open">not tested</span>'}</td>`).join('')}</tr>`
          : '';
      };
    return `<h2>${R.length > 1 ? 'All apps side by side' : 'Tested so far'}</h2>${copyRow(R)}
  <div class="compare" tabindex="0" role="region" aria-label="All apps side by side"><table><thead><tr><th>App</th>${R.map((r, i) => `<th scope="col">${esc(H[i])}<br><small class="soft">${esc(r.phone.model)}, ${r.answers.length} codes</small><br><button type="button" class="quiet" data-run="${r.id}">Open</button></th>`).join('')}</tr></thead><tbody>${[...E.MAIN, ...E.Q.filter(q => q.w < 2.5)].map(row).join('')}</tbody></table></div>`;
  }
  function report() {
    const R = tests(),
      H = heads(R);
    return (
      'QR scanner test, summary\n' +
      R.map((r, i) => {
        const T = judged(r),
          P = r.phone;
        return (
          `\n== ${H[i]} | ${P.model}${P.os ? ' | ' + P.os : ''}${P.note ? ' | ' + P.note : ''} ==\n${r.started.slice(0, 10)}, ${r.answers.length} codes, screen ${r.screen.w}x${r.screen.h} at ${Math.round(100 * r.screen.dpr)} %, ${r.px} screen pixels per point\n${T.mainTotal - T.mainLeft} of ${T.mainTotal} main questions answered${T.shaky || T.wavering ? '. ANSWERS CHANGED for the same code' : ''}${T.fooled ? '. IMPOSSIBLE CODES MARKED AS READ, no result' : ''}\n` +
          E.Q.filter(q => T.results[q.i].tested)
            .map(q => `${q.title}: ${brief(T.results[q.i], q, r.answers, T.late)}`)
            .join('\n') +
          '\n'
        );
      }).join('')
    );
  }
  async function copy(text, box, msg) {
    box.hidden = false;
    box.value = text;
    box.focus();
    box.select();
    let ok = false;
    try {
      await navigator.clipboard.writeText(text);
      ok = true;
    } catch (e) {
      try {
        ok = document.execCommand('copy');
      } catch (x) {}
    }
    if (ok) box.hidden = true;
    msg.textContent = ok
      ? 'Copied. You can paste it into a message.'
      : 'Copying is blocked here. The text below is selected, please copy it by hand.';
  }
  function wire(el) {
    const c = el.querySelector('#all-copy');
    if (!c) return;
    c.onclick = () => copy(report(), el.querySelector('#all-raw'), el.querySelector('#all-msg'));
    el.querySelectorAll('[data-phone]').forEach(
      b =>
        (b.onclick = () => {
          const R = tests();
          download(R.filter(r => r.phone.model === phones(R)[b.dataset.phone]));
        }),
    );
    el.querySelectorAll('[data-run]').forEach(
      b =>
        (b.onclick = () => {
          const id = b.dataset.run;
          run = stored(id) || store.runs[id];
          store.runs[id] = run;
          store.last = id;
          summary();
        }),
    );
  }
  function summary(stopped) {
    calm();
    phase = 'idle';
    closing = false;
    run.finished = true;
    think(true);
    if (run.answers.length && stopped) stamp(run);
    const T = thought,
      P = run.phone,
      S = $('sum');
    const settled = T.settled,
      groups = [...new Set(E.Q.map(q => q.group))],
      done = T.mainTotal - T.mainLeft;
    const item = q => {
      const r = T.results[q.i];
      return `<div class="item pic">${picture(q)}<b>${q.title}</b>${pill(r, q)}<p>${words(r, q)}</p></div>`;
    };
    const block = g => {
      const all = E.Q.filter(q => q.group === g),
        open = all.filter(q => !T.results[q.i].tested),
        seen = all.filter(q => T.results[q.i].tested);
      return `<section><h3>${g}</h3>${seen.map(item).join('')}${open.length ? `<details><summary>${open.length} not tested yet</summary>${open.map(item).join('')}</details>` : ''}</section>`;
    };
    const unsure = run.answers.filter(a => a.r === 'unsure').length,
      plainOk = run.answers.some(a => a.kind === 'control' && a.r === 'yes');
    const ready = T.done || run.answers.length >= 20;
    if (run.follow && !todo().length) delete run.follow;
    $('past').innerHTML = '';
    S.innerHTML = `<h1>${esc(P.model || 'Phone')}, ${esc(P.app || 'app')}</h1><p class="soft" style="margin-top:8px">${esc([P.os, P.note].filter(Boolean).join('. '))}</p>
  <p style="margin-top:16px;font-size:20px"><b>Thank you. ${plainOk ? (T.done ? 'The main questions are answered.' : `${done} of ${T.mainTotal} main questions are answered.`) : 'The plain code was never read, so there is no result yet.'}</b> ${T.done || !plainOk ? '' : 'You can stop here, or continue to answer more. '}${settled ? `This phone read <b>${T.results.filter(r => r.status === 'free' || r.status === 'limit').length} of the ${settled} changes</b> we are sure about, some only up to a limit. ` : ''}${run.answers.length} codes shown${unsure ? `, ${unsure} of them "not sure"` : ''}. ${T.total - settled} of all ${T.total} questions are still open.</p>
  <div class="row" style="margin-top:20px"><button id="s-go"${ready ? '' : ' class="main"'}>${run.answers.length >= 20 ? 'Continue with follow-up codes' : 'Continue this test'}</button><button id="s-app"${ready ? ' class="main"' : ''}>Test the next app</button><button id="s-new">Another phone</button><button id="s-csv">Download results (CSV)</button></div>
  <ul class="facts">${facts()
    .map(f => `<li>${f}</li>`)
    .join('')}</ul>
  <p style="max-width:75ch">This list shows which changes to a QR code this phone can cope with. <b>Can read it</b> means a designer is free to do this. <b>Cannot read it</b> means this part has to stay as it is in a normal code. It holds for this phone, this app, this screen and this distance. A <b>point</b> is one small square of the code. The other names are for people who design QR codes. You do not need to know them. They are explained in docs/elements.md.</p>
  <div class="cols">${groups.map(block).join('')}</div><p id="save2" style="margin-top:26px"></p>`;
    S.querySelector('.facts').insertAdjacentHTML(
      'beforebegin',
      tests().length > 1
        ? `<div id="both" style="margin:26px 0 34px">${overview()}</div><h2>${esc(P.app)} in detail</h2>`
        : `<div id="both">${copyRow([])}</div>`,
    );
    wire(S);
    $('s-app').onclick = () => {
      store.form = { ...store.form, model: P.model, os: P.os, app: '', note: P.note };
      keepLocal();
      startView();
      $('f-app').focus();
    };
    $('s-new').onclick = () => {
      store.form = { limit: store.form.limit };
      keepLocal();
      startView();
      $('f-model').focus();
    };
    $('s-go').onclick = () => {
      plan();
      enter(true);
    };
    $('s-csv').onclick = () => download([run], P.app);
    show('sum');
    tell();
  }
  startView();
}
