"""Live typing on a web page: run on the Pi, open http://hermes.local:8000 . Standard library only.

A typebar's shaft is a bright stripe at rest; when the bar swings, its stripe goes dark.
"Calibrate" photographs the resting stripes, then asks for each letter once to learn which is which.
"""
import json
import signal
import struct
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from operator import itemgetter, lt
from pathlib import Path

W, H = 768, 432
FRAME = W * H * 3 // 2
CAMERA = ["rpicam-vid", "-n", "-t", "0", "--mode", "1536:864", "--width", str(W), "--height",
          str(H), "--framerate", "60", "--codec", "yuv420", "--autofocus-mode", "auto",
          "--shutter", "12000", "--ev", "1.5", "--flush", "-o", "-"]
# where the shafts are in the picture: specific to the camera position of 2026-12-14
AREA = [(0, 0), (767, 0), (767, 240), (690, 285), (640, 285), (560, 240), (470, 180),
        (400, 135), (300, 98), (150, 60), (0, 38)]
LETTERS = "yuiophjklnm"
ACROSS = "yhnujmikolp"  # the order of their typebars in the picture, left to right
CALIB = Path.home() / "calib.json"
ON = 0.7  # dark fraction that counts a bar as moving
# Typing is judged by how long a bar stays dark: one strike lasts about 11-17 frames, while a
# double letter typed fast keeps it dark for 20 or more, often with no gap at all.
DARK, BRIDGE = 0.8, 4  # darkness of a strike; lighter frames that do not end it
ONCE, TWICE = 8, 20  # dark frames that make one letter, and two
OFF = 0.3  # calibrating: darkness below this is ignored
QUIET = 30  # calibrating: still frames that end a movement
ENOUGH = 4.0  # calibrating: least summed darkness that counts as a key, not a flicker


def limits():
    """For each row, the lowest column range inside AREA: a list of (first, last) columns."""
    rows = []
    for y in range(H):
        xs = []
        for (x1, y1), (x2, y2) in zip(AREA, AREA[1:] + AREA[:1]):
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        rows.append((int(xs[0]), int(xs[-1])) if len(xs) > 1 else (0, -1))
    return rows


def find_stripes(rest):
    """rest: W*H grayscale bytes. Returns [(pixel indexes, dark thresholds)] per stripe."""
    total = [[0] * (W + 1)]
    for y in range(H):
        run, row, above = 0, [0], total[-1]
        for x in range(W):
            run += rest[y * W + x]
            row.append(above[x + 1] + run)
        total.append(row)
    bright = set()
    for y, (first, last) in enumerate(limits()):
        top, bottom = max(y - 10, 0), min(y + 11, H)
        for x in range(first, last + 1):
            left, right = max(x - 10, 0), min(x + 11, W)
            area = (bottom - top) * (right - left)
            mean = (total[bottom][right] - total[top][right] - total[bottom][left]
                    + total[top][left]) / area
            if rest[y * W + x] > mean * 1.2 + 4 and rest[y * W + x] > 30:
                bright.add(y * W + x)
    # erode so neighbouring stripes do not touch
    core = {p for p in bright if p + 1 in bright and p + W in bright and p + W + 1 in bright}
    stripes = []
    while core:
        stack = [core.pop()]
        part = []
        while stack:
            p = stack.pop()
            part.append(p)
            for q in (p - 1, p + 1, p - W, p + W):
                if q in core:
                    core.remove(q)
                    stack.append(q)
        if len(part) < 120:
            continue
        part.sort(key=lambda p: p % W)
        n = 24
        points = [max(part[len(part) * i // n: len(part) * (i + 1) // n], key=rest.__getitem__)
                  for i in range(n)]
        stripes.append((points, [rest[p] * 0.55 for p in points]))
    stripes.sort(key=lambda s: s[0][0] % W + 0.8 * (s[0][0] // W))
    return stripes


class Detector:
    def __init__(self, stripes):
        self.stripes = stripes
        self.cache = {}
        self.offset = (0, 0)  # how far the basket has moved since the resting picture
        self.dark_for = [0] * len(stripes)  # dark frames of the movement in progress
        self.light_for = [0] * len(stripes)

    def dark(self, frame, offset):
        """Dark fraction of every stripe, looking `offset` pixels from the resting place."""
        if offset not in self.cache:
            move = offset[1] * W + offset[0]
            self.cache[offset] = [
                (itemgetter(*[min(max(p + move, 0), W * H - 1) for p in points]), limit)
                for points, limit in self.stripes]
        return [sum(map(lt, get(frame), limit)) / len(limit) for get, limit in self.cache[offset]]

    def follow(self, frame):
        """Step one pixel towards wherever most stripes are still bright."""
        x, y = self.offset
        best = None
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            offset = (min(max(x + dx, -12), 12), min(max(y + dy, -12), 12))
            dark = self.dark(frame, offset)
            score = sum(sorted(dark)[:-3])  # ignore the bars that are swinging
            if best is None or score < best[0]:
                best = (score, offset, dark)
        self.offset = best[1]
        return best[2]

    def feed(self, frame):
        """Returns the stripe numbers struck in this frame."""
        dark = self.last = self.follow(frame)
        if sum(d > ON for d in dark) > 6:  # a hand or the light
            return []
        struck = []
        for i, d in enumerate(dark):
            if d > DARK:
                self.dark_for[i] += 1
                self.light_for[i] = 0
                if self.dark_for[i] in (ONCE, TWICE):
                    struck.append(i)
            elif self.dark_for[i]:
                self.light_for[i] += 1
                if self.light_for[i] > BRIDGE:
                    self.dark_for[i] = 0
        return struck


# A strip of the room seen below the cover. Each carriage step tilts the machine a hair, so the
# room slides sideways a fraction of a pixel; a step with no typebar strike is a space.
STRIP_ROWS, STRIP_COLS = range(384, 432, 4), slice(260, 690)
STEP, SPAN = 0.14, 9  # pixels that count as a step; frames averaged each side of it
MATCH = 15  # frames: a strike this close to a step belongs to it


class Carriage:
    def __init__(self):
        self.ref, self.base = None, 0.0
        self.recent = []  # the last 2 * SPAN positions
        self.peak, self.at, self.count = 0.0, 0, 0

    def position(self, frame):
        """Sideways position of the background, in pixels, to a fraction of a pixel."""
        first, last = STRIP_COLS.start, STRIP_COLS.stop
        line = list(map(sum, zip(*[frame[y * W + first: y * W + last] for y in STRIP_ROWS])))
        if self.ref is None:
            self.ref = line
        ref = self.ref
        slope = [(b - a) / 2 for a, b in zip(ref, ref[2:])]
        change = [b - a for a, b in zip(ref[1:-1], line[1:-1])]
        level = sum(change) / len(change)  # overall brightness drift is not movement
        power = sum(g * g for g in slope) or 1
        moved = -sum((c - level) * g for c, g in zip(change, slope)) / power
        x = self.base + moved
        if abs(moved) > 0.8:  # start again from here before the estimate goes wrong
            self.ref, self.base = line, x
        return x

    def feed(self, frame):
        """Returns the frame number of a step once it is clear there was one, else None."""
        self.count += 1
        self.recent = (self.recent + [self.position(frame)])[-2 * SPAN:]
        if len(self.recent) < 2 * SPAN:
            return None
        # positive when the carriage advances; a return or a bumped table goes elsewhere
        jump = sorted(self.recent[:SPAN])[SPAN // 2] - sorted(self.recent[SPAN:])[SPAN // 2]
        if STEP < jump < 1.5:
            if jump > self.peak:
                self.peak, self.at = jump, self.count - SPAN
        elif self.peak:
            self.peak = 0.0
            return self.at
        return None


class State:
    def __init__(self):
        self.detector = None
        self.stripes = []
        self.letters = {}  # stripe number -> letter
        self.text = ""
        self.step = None  # index into LETTERS while calibrating
        self.message = "press Calibrate"
        self.latest = b""
        self.samples = []  # resting frames being collected
        self.collect = 0
        self.count = 0  # frames processed
        self.sums, self.still = None, 0  # the movement being watched while calibrating
        self.trace = None  # file: every bar's darkness in every frame, for tuning
        self.moves = None  # file: carriage position in every frame, for tuning
        self.forget()

    def forget(self):
        """Start the carriage watch afresh, with nothing waiting to be matched."""
        self.carriage = Carriage()
        self.strikes = []  # [frame number, place in the text, matched to a step]
        self.steps = []  # frame numbers of steps not yet judged

    def spaces(self, data):
        step = self.carriage.feed(data)
        now = self.carriage.count
        if step is not None:
            self.steps.append(step)
        while self.steps and now - self.steps[0] > MATCH:  # any strike for it has arrived
            step = self.steps.pop(0)
            near = [k for k in self.strikes if not k[2] and abs(k[0] - step) <= MATCH]
            if near:
                min(near, key=lambda k: abs(k[0] - step))[2] = True
                continue
            later = [k for k in self.strikes if k[0] > step]
            place = later[0][1] if later else len(self.text)
            self.text = self.text[:place] + " " + self.text[place:]
            for k in later:
                k[1] += 1
        self.strikes = [k for k in self.strikes if now - k[0] <= 4 * MATCH]

    def load(self):
        try:
            data = json.loads(CALIB.read_text())
        except (OSError, ValueError):
            return
        self.stripes = data["stripes"]
        self.letters = {int(k): v for k, v in data["letters"].items()}
        self.detector = Detector(self.stripes)
        self.message = "ready (saved calibration)"

    def save(self):
        CALIB.write_text(json.dumps({"stripes": self.stripes, "letters": self.letters}))

    def calibrate(self):
        self.detector, self.step, self.letters, self.text = None, None, {}, ""
        self.message = "hands off: looking at the resting bars..."
        self.samples, self.collect = [], 90

    def map_stripes(self):
        rest = bytes(sorted(v)[len(v) // 2] for v in zip(*self.samples))
        self.samples = []
        # kept for tuning the stripe finder on the exact picture it saw
        CALIB.with_name("rest.pgm").write_bytes(b"P5 %d %d 255\n" % (W, H) + rest)
        self.stripes = find_stripes(rest)
        if len(self.stripes) < 10:
            self.message = f"only {len(self.stripes)} stripes found: check the camera view"
            return
        self.detector = Detector(self.stripes)
        self.step = 0
        self.message = f"{len(self.stripes)} bars found"

    def struck(self, stripe):
        if self.step is None:
            # untaught bars are ignored: the dim edge ones flicker like strikes
            self.text += self.letters.get(stripe, "")
        elif stripe not in self.letters:
            ask = LETTERS[self.step]
            here = ACROSS.index(ask)
            if all((other < stripe) == (ACROSS.index(c) < here)
                   for other, c in self.letters.items()):
                self.letters[stripe] = ask
                self.message = f"got {ask}"
                self.advance(1)
            else:
                self.message = f"saw a bar in the wrong place: type {ask} again"

    def advance(self, by):
        self.step += by
        if self.step >= len(LETTERS):
            self.step, self.message = None, "ready: type"
            self.save()

    def undo(self):
        if self.step:
            self.step -= 1
            self.letters = {k: v for k, v in self.letters.items() if v != LETTERS[self.step]}
        else:
            self.text = self.text[:-1]

    def status(self):
        ask = LETTERS[self.step] if self.step is not None else None
        return {"text": self.text[-400:], "ask": ask, "message": self.message,
                "frames": self.count}

    def frame(self, data):
        """data: one grayscale W*H frame."""
        self.latest = data
        self.count += 1
        if self.collect:
            self.collect -= 1
            if self.collect % 10 == 0:
                self.samples.append(data)
            if not self.collect:
                self.map_stripes()
        elif self.detector:
            struck = self.detector.feed(data)
            if self.step is None:
                if self.trace:  # one byte per bar per frame
                    self.trace.write(bytes(int(d * 255) for d in self.detector.last))
                if self.moves and self.carriage.recent:  # carriage position, one float a frame
                    self.moves.write(struct.pack("<f", self.carriage.recent[-1]))
                for stripe in struck:
                    self.struck(stripe)
                    if stripe in self.letters:
                        self.strikes.append([self.carriage.count + 1, len(self.text) - 1, False])
                self.spaces(data)
            else:
                self.watch_movement(self.detector.last)

    def watch_movement(self, dark):
        """While calibrating, judge a whole movement: the bar that was dark the most."""
        if 0 < sum(d > ON for d in dark) <= 6:
            self.sums = self.sums or [0.0] * len(dark)
            self.sums = [s + max(d - OFF, 0) for s, d in zip(self.sums, dark)]
            self.still = 0
        elif self.sums:
            self.still += 1
            if self.still >= QUIET:
                order = sorted(range(len(dark)), key=self.sums.__getitem__, reverse=True)
                print("movement:", [(i, round(self.sums[i], 1)) for i in order[:3]], flush=True)
                if self.sums[order[0]] >= ENOUGH:
                    self.struck(order[0])
                    print(" ", self.message, flush=True)
                self.sums = None


state = State()
lock = threading.Lock()


def watch(proc):
    while True:
        data = proc.stdout.read(FRAME)
        if len(data) < FRAME:
            state.message = "camera stopped"
            return
        with lock:
            state.frame(data[: W * H])


def picture():
    """Half-size grayscale BMP of the latest frame."""
    data = state.latest
    if not data:
        return b""
    w, h = W // 2, H // 2
    # shade 255 is kept for the green marks on the bars the detector is watching
    body = bytearray(b"".join(data[y * W: y * W + W: 2] for y in range(H - 2, -1, -2))
                     .translate(bytes(range(255)) + b"\xfe"))
    for points, _ in state.stripes:
        for p in points:
            body[(h - 1 - p // W // 2) * w + p % W // 2] = 255
    palette = b"".join(bytes((i, i, i, 0)) for i in range(255)) + bytes((0, 255, 0, 0))
    start = 54 + len(palette)
    return (struct.pack("<2sIHHI", b"BM", start + len(body), 0, 0, start)
            + struct.pack("<IiiHHIIiiII", 40, w, h, 1, 8, 0, len(body), 0, 0, 256, 0)
            + palette + body)


PAGE = b"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>Hermes live</title>
<style>body{margin:8px;background:#111;color:#eee;font:18px sans-serif}
button{font:20px sans-serif;margin:4px;padding:12px 20px}
#t{font:32px monospace;background:#fff;color:#000;min-height:4em;padding:12px;
white-space:pre-wrap;word-break:break-all;border-radius:6px}
#a{font:bold 40px monospace;color:#fc0;margin:8px}img{width:100%;max-width:768px}</style>
<button onclick="post('/calibrate')">Calibrate</button>
<button onclick="post('/undo')">Undo</button>
<button onclick="post('/space')">Space</button>
<button onclick="post('/clear')">Clear</button>
<p id=m>connecting</p><div id=a></div><div id=t></div>
<p>Brightness <input id=b type=range min=50 max=300 value=150 oninput=look()>
Contrast <input id=c type=range min=50 max=300 value=150 oninput=look()></p><img id=v>
<script>
const post = u => fetch(u, {method: 'POST'});
async function watch() {
  try {
    const j = await (await fetch('/status', {cache: 'no-store'})).json();
    m.textContent = j.message; t.textContent = j.text;
    a.textContent = j.ask ? 'type: ' + j.ask : '';
  } catch (e) { m.textContent = 'connection lost, retrying'; }
  setTimeout(watch, 200);
}
function picture() {
  v.onload = v.onerror = () => setTimeout(picture, 1500);
  v.src = '/frame.bmp?' + Date.now();
}
function look() {
  v.style.filter = `brightness(${b.value}%) contrast(${c.value}%)`;
  localStorage.look = b.value + ' ' + c.value;
}
if (localStorage.look) [b.value, c.value] = localStorage.look.split(' ');
look(); watch(); picture();
</script>"""


class Handler(BaseHTTPRequestHandler):
    def reply(self, kind, body, code=200):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        if self.path.startswith("/frame.bmp"):
            body = picture()
            self.reply("image/bmp", body, 200 if body else 503)
        elif self.path == "/status":
            self.reply("application/json", json.dumps(state.status()).encode())
        else:
            self.reply("text/html", PAGE)

    def do_POST(self):
        with lock:
            if self.path == "/calibrate":
                state.calibrate()
            elif self.path == "/undo":
                state.undo()
                state.forget()
            elif self.path == "/space":
                state.text += " "
            elif self.path == "/clear":
                state.text = ""
                state.forget()
                if state.trace:  # the log covers the same typing as the box
                    state.trace.seek(0)
                    state.trace.truncate()
                if state.moves:
                    state.moves.seek(0)
                    state.moves.truncate()
        self.reply("application/json", json.dumps(state.status()).encode())

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    state.load()
    state.trace = CALIB.with_name("trace.bin").open("wb")
    state.moves = CALIB.with_name("moves.bin").open("wb")
    camera = subprocess.Popen(CAMERA, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              bufsize=FRAME * 2)
    threading.Thread(target=watch, args=(camera,), daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
    try:
        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    finally:
        camera.terminate()
