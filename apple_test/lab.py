"""Asks one detector about many pictures until the time is up. Every question is a line in log.jsonl.

An experiment is a generator: it yields lists of Ask and gets lists of Got back, so it can choose the
next pictures by the answers. It never knows which detector it talks to.

    python apple_test/limits.py OUT --detector zxing-cpp --seconds 60 --files decoder --only NAME
"""
import hashlib
import importlib
import json
import queue
import threading
import time
import traceback
import zlib
from concurrent.futures import BrokenExecutor, ProcessPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path

import cv2
import numpy as np

from detectors import png

MAKERS, EXPERIMENTS = {}, []
APPLE_TELLS = ("corners", "version", "mask", "level", "inverted")  # an experiment sees no more than this
SENTINELS_EVERY = 10  # seconds
MOST_PICTURES = 300
FIRST_EXTRA, LAST_EXTRA = 9, 17  # numbers in the plan: each job can start these at another one and goes round
AT_ONCE = 12  # experiments side by side: enough to keep three processes busy


@dataclass
class Ask:
    maker: str  # the log needs only this and params to draw the picture again
    params: dict  # JSON values only; the maker gets them as they come back from JSON (lists, no tuples)
    text: str | None = None  # expected text; None: any
    # Free, for the log and the analysis. Three words have a meaning: "fresh": True asks again although the
    # answer is known, "keep": "name" saves the picture as pictures/name.png, "new process": True
    note: dict = field(default_factory=dict)
    jitter: int = 0  # 1, 2, ...: a tiny fixed disturbance of the finished picture, see jitter()


@dataclass
class Got:
    read: bool | None = None  # None = void: no answer. With text=None: True if any text came back
    text: str | None = None  # the expected text if it was read, otherwise the first one
    texts: list = field(default_factory=list)
    old: str | None = None  # the same for the older decoder
    old_void: bool = True
    more: dict = field(default_factory=dict)  # APPLE_TELLS, and "codes" if there are several
    line: int = 0
    ms: float = 0  # time inside the detector; longer when several processes are busy


@dataclass
class Sure:
    word: str
    votes: str
    lines: list


@dataclass
class Experiment:
    name: str
    run: object
    order: int
    most: int
    after: list


def maker(function):
    """Registers a pure function(**params) -> uint8 picture, grey or BGR. Called in several processes."""
    MAKERS[function.__name__] = function
    return function


def experiment(order, most, name=None, after=None):
    """order: number in the plan, lower ones are served first. most: answers at most. name: for several
    experiments from one function. after: one or several names; starts only when all of those have ended."""
    def register(function):
        EXPERIMENTS.append(Experiment(name or function.__name__, function, order, most,
                                      [after] if isinstance(after, str) else list(after or ())))
        return function
    return register


def tweak(picture, noise=0, shift=(0, 0), scale=1.0, turn=0.0, seed=0):
    """Moves (pixels), resizes and turns (degrees) the picture about its middle, then adds up to +-noise grey levels."""
    high, wide = picture.shape[:2]
    if shift != (0, 0) or scale != 1 or turn:
        move = cv2.getRotationMatrix2D((wide / 2 - .5, high / 2 - .5), turn, scale)
        move[:, 2] += shift
        picture = cv2.warpAffine(picture, move, (wide, high), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    if noise:
        grain = np.random.default_rng(seed).integers(-noise, noise + 1, (high, wide), np.int16)
        picture = cv2.add(picture, grain if picture.ndim == 2 else cv2.merge([grain] * 3), dtype=cv2.CV_8U)
    return picture


def jitter(picture, k):
    """The same picture, a little different: light noise, moved by less than a pixel, up to 1% larger or smaller."""
    if not k:
        return picture
    x, y, size = np.random.default_rng(k).uniform(-1, 1, 3)
    return tweak(picture, 2, (.7 * x, .7 * y), 1 + .01 * size, seed=k)


def jittered(ask, k):
    return replace(ask, jitter=k)


def confirm(lab, asks, votes=5):
    """Is an answer more than luck? Asks jittered variants of each Ask. Use it inside an experiment:
        for sure in (yield from confirm(lab, [ask, ...])): sure.word, sure.votes, sure.lines
    word: "sure yes" (4 or 5 of 5), "sure no" (1 or 0), "borderline", or "unclear" if too many were void."""
    got = yield [jittered(ask, k) for ask in asks for k in range(1, votes + 1)]
    out = []
    for i in range(0, len(got), votes):
        valid = [g for g in got[i:i + votes] if g.read is not None]
        yes, lines = sum(g.read for g in valid), [g.line for g in valid]
        share = yes / max(len(valid), 1)
        word = ("unclear" if len(valid) < .6 * votes else "sure yes" if share >= .75 else "sure no" if share <= .25 else "borderline")
        out.append(Sure(word, f"{yes} of {len(valid)}", lines))
        lab.write(kind="sure", word=word, yes=yes, of=len(valid), lines=lines)
    return out


def fingerprint(picture):
    return hashlib.sha1(repr(picture.shape).encode() + picture.tobytes()).hexdigest()[:16]


def draw(name, params, k):
    """Runs in a process of its own: (PNG, size, hash, milliseconds)."""
    start = time.perf_counter()
    picture = jitter(MAKERS[name](**params), k)
    return png(picture), picture.shape[1::-1], fingerprint(picture), (time.perf_counter() - start) * 1e3


def load_makers(files):
    cv2.setNumThreads(1)
    for file in files:
        try:
            importlib.import_module(file)
        except Exception:  # reported by limits.py
            pass


def replay(log, line):
    """The picture of one line of the log, and whether it is the same to the last bit."""
    with open(log, encoding="utf-8") as file:
        row = json.loads(file.readlines()[line - 1])
    picture = jitter(MAKERS[row["maker"]](**row["params"]), row["jitter"])
    return picture, fingerprint(picture) == row["hash"]


def plain_json(value):
    return value.item() if isinstance(value, np.generic) else value.tolist() if isinstance(value, np.ndarray) else str(value)


def texts_of(answer):
    return [code["text"] for code in answer.codes if code.get("text")]


class Batch:
    def __init__(self, asks):
        self.got, self.open, self.done = [Got() for _ in asks], len(asks), threading.Event()
        self.over = False


class Lab:
    def __init__(self, out, seed=1, facts=None):
        """facts: written into every line (which Mac)."""
        self.out, self.seed, self.facts = Path(out), seed, facts or {}
        self.out.mkdir(parents=True, exist_ok=True)
        self._log, self._lock, self._lines = open(self.out / "log.jsonl", "w", encoding="utf-8"), threading.Lock(), 0
        self._start = self._end = time.monotonic()
        self._number, self._seen, self._known, self._kept, self.answers = 0, {}, {}, 0, 0
        self._pool, self._drawers, self._early = None, 0, {}
        self.first_extra = FIRST_EXTRA  # the extra question that comes first
        self.sentinels = []  # [(Ask, must it be read)], asked by every process now and then

    # ---- for experiments

    def left(self):
        """Seconds until everything ends."""
        return self._end - time.monotonic()

    def rng(self, name):
        return np.random.default_rng([self.seed, zlib.crc32(name.encode())])

    def share(self, name, value):
        """Hands a result to another experiment of this round."""
        self._known[name] = value
        self.write(kind="known", name=name, value=value)

    def known(self, name, default=None):
        return self._known.get(name, default)

    def finding(self, name, question, value, last_yes=None, last_no=None, votes=None, finished=True, lines=(), **more):
        self.write(kind="finding", experiment=name, question=question, value=value, last_yes=last_yes, last_no=last_no,
                   votes=votes, finished=finished, lines=list(lines),
                   order=getattr(threading.current_thread(), "order", 0), **more)

    # ---- the machinery

    def write(self, **row):
        row = {"t": round(time.monotonic() - self._start, 3), "seed": self.seed, **self.facts, **row}
        with self._lock:
            self._log.write(json.dumps(row, default=plain_json) + "\n")
            self._log.flush()  # the operating system has it now: a crash of this process loses nothing
            self._lines += 1
            return self._lines

    def draw_with(self, files, processes=3):
        """Drawing can take longer than asking, so it has processes of its own. files: where the makers are."""
        self._pool = ProcessPoolExecutor(processes, initializer=load_makers, initargs=(files,))
        self._drawers = processes + 1

    def draw_early(self, asks):
        """So that the time to answer them doesn't include drawing."""
        jobs = {self._key(ask)[1]: self._pool.submit(draw, ask.maker, self._key(ask)[0], ask.jitter) for ask in asks}
        self._early = {key: job.result() for key, job in jobs.items()}

    def until(self, end):
        """end: time.monotonic() at which everything is over."""
        self._end = end

    def start_queue(self):
        """Pictures wait in _todo until they are drawn and in _ready until a detector is free."""
        self._todo, self._ready, self._workers = queue.PriorityQueue(), queue.PriorityQueue(), 0
        self._room = threading.Semaphore(self._drawers + 2)  # never draw far ahead, the order would suffer
        for _ in range(self._drawers):
            threading.Thread(target=self._draw, args=(self._todo, self._ready, self._room), daemon=True).start()

    def close(self):
        """Ends the threads, not the processes."""
        for _ in range(self._workers):
            self._ready.put((-2, self._next(), None))
        for _ in range(self._drawers):
            self._todo.put((-2, self._next(), None))

    def use(self, pairs):
        """pairs: [(detector, older detector or None)]. One more thread for each."""
        for pair in pairs:
            threading.Thread(target=self._work, args=(self._ready, self._room, self._workers, *pair), daemon=True).start()
            self._workers += 1

    def _key(self, ask):
        """The params as the maker gets them, and the name under which the answer is remembered."""
        params = json.loads(json.dumps(ask.params, default=plain_json))
        return params, json.dumps([ask.maker, params, ask.jitter], sort_keys=True)

    def _draw(self, todo, ready, room):
        while True:
            turn, number, batch, *rest = todo.get()
            if batch is None:
                return
            if batch.over:
                continue
            room.acquire()
            ask, drawn = rest[1], None
            params, key = self._key(ask)
            if key not in self._seen or ask.note.get("fresh"):
                try:
                    drawn = self._early.get(key) or self._pool.submit(draw, ask.maker, params, ask.jitter).result()
                except BrokenExecutor:
                    pass  # look() draws it then
                except Exception as problem:
                    drawn = problem
            ready.put((turn, number, batch, *rest, drawn))

    def look(self, ask, detector, old=None, worker=0, name="", retry=False, drawn=None):
        """Draws (if it isn't yet), asks and logs one picture."""
        params, key = self._key(ask)
        if key in self._seen and not ask.note.get("fresh"):
            answer, old_answer, line = self._seen[key]
            self.write(kind="again", experiment=name, same_as=line, expected=ask.text, note=ask.note)
            return self._got(ask, answer, old_answer, line)
        if isinstance(drawn, Exception):
            raise drawn
        data, size, mark, draw_ms = drawn or draw(ask.maker, params, ask.jitter)
        if ask.note.get("new process"):
            detector.close()
        answer = detector.ask(data, size, self.left())
        old_answer = old.ask(data, size, self.left()) if old else None
        got = self._got(ask, answer, old_answer, 0)
        first = answer.codes[0] if answer.codes else {}
        got.line = self.write(
            kind="ask", experiment=name, maker=ask.maker, params=params, jitter=ask.jitter, expected=ask.text, note=ask.note,
            hash=mark, size=size, read=got.read, texts=got.texts, void=answer.error,
            old=old_answer and texts_of(old_answer), old_void=old_answer and old_answer.error,
            ms=round(answer.ms, 1), old_ms=old_answer and round(old_answer.ms, 1), draw_ms=round(draw_ms, 1),
            worker=worker, restarts=detector.restarts, **({"retry": True} if retry else {}), **got.more,
            # what Apple doesn't tell, only to check conclusions with
            answer_key={k: v for k, v in first.items() if k in ("grid", "stage", "wrong_share")} or None)
        with self._lock:
            self.answers += 1
        if answer.error is None:
            self._seen[key] = answer, old_answer, got.line
        if ask.note.get("keep") and self._kept < MOST_PICTURES:
            self._kept += 1
            (self.out / "pictures").mkdir(exist_ok=True)
            (self.out / "pictures" / f"{ask.note['keep']}.png").write_bytes(data)
        return got

    def _got(self, ask, answer, old, line):
        def pick(texts):
            return ask.text if ask.text in texts else texts[0] if texts else None
        got = Got(old_void=not old or old.error is not None, line=line, ms=answer.ms)
        if not got.old_void:
            got.old = pick(texts_of(old))
        if answer.error is None:
            got.texts = texts_of(answer)
            got.text = pick(got.texts)
            got.read = bool(got.texts) if ask.text is None else ask.text in got.texts
            codes = [{k: c[k] for k in ("text", *APPLE_TELLS) if c.get(k) is not None} for c in answer.codes]
            best = next((c for c in codes if c.get("text") == got.text), {})
            got.more = {k: v for k, v in best.items() if k != "text"}
            if len(codes) > 1:
                got.more["codes"] = codes
        return got

    def _work(self, ready, room, worker, detector, old):
        checked = time.monotonic() - SENTINELS_EVERY * worker / 3  # not all at the same moment
        while True:
            _, _, batch, *rest = ready.get()
            if batch is None:
                return
            room.release()
            place, ask, name, retry, drawn = rest
            if batch.over:
                continue
            try:
                if time.monotonic() - checked > SENTINELS_EVERY:
                    checked = time.monotonic()
                    self._check(worker, detector, old)
                got = self.look(ask, detector, old, worker, name, retry, drawn)
                if got.read is None and not retry:  # once more, as the next one
                    self._todo.put((-1, self._next(), batch, place, ask, name, True))
                    continue
                batch.got[place] = got
            except Exception:
                self.write(kind="bug", experiment=name, maker=ask.maker, params=ask.params, error=traceback.format_exc()[-1500:])
            with self._lock:
                batch.open -= 1
            if not batch.open:
                batch.done.set()

    def _check(self, worker, detector, old):
        for ask, must in self.sentinels:
            got = self.look(Ask(ask.maker, ask.params, ask.text, {"fresh": True}), detector, old, worker, "sentinel")
            if got.read is not must:
                self.write(kind="alarm", worker=worker, line=got.line, must=must, read=got.read)
                detector.close()  # the next question starts a new process

    def _next(self):
        with self._lock:
            self._number += 1
            return self._number

    def ask_all(self, asks, name, order=0):
        """The answers in the same order, or None if the time was up before."""
        batch = Batch(asks)
        for place, ask in enumerate(asks):
            self._todo.put((order, self._next(), batch, place, ask, name, False))
        if asks and not batch.done.wait(max(0, self.left())):
            batch.over = True
            return None
        return batch.got

    def _drive(self, one, ended):
        asked, steps, how = 0, one.run(self), "finished"
        threading.current_thread().order = one.order  # for finding()
        try:
            asks = next(steps)
            while True:
                if asked + len(asks) > 3 * one.most:  # runs wild
                    how = "wanted too much"
                    steps.close()
                    break
                asked += len(asks)
                got = self.ask_all(asks, one.name, self._turn(one))
                if got is None or self.left() <= 0:
                    how = "out of time"
                    steps.close()
                    break
                asks = steps.send(got)
        except StopIteration:
            pass
        except Exception:
            how = "bug"
            self.write(kind="bug", experiment=one.name, error=traceback.format_exc()[-1500:])
        self.write(kind="experiment", experiment=one.name, asked=asked, ended=how)
        ended.put(one.name)

    def _turn(self, one):
        """The place in the queue. The extra questions start with self.first_extra."""
        if not FIRST_EXTRA <= one.order < LAST_EXTRA + 1:
            return one.order
        count, number = LAST_EXTRA - FIRST_EXTRA + 1, int(one.order)
        return FIRST_EXTRA + (number - self.first_extra) % count + one.order - number

    def run(self, only=None):
        """Every experiment once, in order, several side by side. What comes first is served first."""
        self._known = {}
        waiting = sorted((one for one in EXPERIMENTS if not only or one.name in only), key=self._turn)
        self.write(kind="round", seconds=round(self.left(), 1), orders={one.name: one.order for one in waiting})
        open_, running, ended = {one.name for one in waiting}, 0, queue.Queue()
        while open_ and self.left() > 0:
            for one in [one for one in waiting if not open_ & set(one.after)][:AT_ONCE - running]:
                waiting.remove(one)
                running += 1
                threading.Thread(target=self._drive, args=(one, ended), daemon=True).start()
            if not running:  # they wait for each other
                break
            try:
                open_.discard(ended.get(timeout=max(0.01, self.left() + 1)))
                running -= 1
            except queue.Empty:
                break
        while running and self.left() > -1:  # a moment for the last findings
            try:
                ended.get(timeout=0.2)
                running -= 1
            except queue.Empty:
                pass
