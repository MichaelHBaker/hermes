"""Camera page with Record/Stop buttons: run on the Pi, open http://hermes.local:8000 .

Idle: live view for aiming. Recording: the live view pauses (one camera, full rate to the card)
and the clip is saved as ~/clips/<time>.h264 + .pts.
"""
import json
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VIEW = ["rpicam-vid", "-n", "-t", "0", "--mode", "1536:864", "--width", "768", "--height", "432"]
PREVIEW = [*VIEW, "--codec", "mjpeg", "--framerate", "15", "--autofocus-mode", "continuous",
           "-o", "-"]
RECORD = [*VIEW, "--codec", "h264", "--bitrate", "6000000", "--framerate", "120",
          "--autofocus-mode", "auto", "--shutter", "12000", "--ev", "1.5"]
MAX_SECONDS = 120
CLIPS = Path.home() / "clips"

lock = threading.Lock()
frame = b""
camera = None
clip = None  # path without suffix while recording
last = None  # summary of the last finished clip


def read_preview(proc):
    global frame
    buf = b""
    while chunk := proc.stdout.read1(65536):
        buf += chunk
        while (end := buf.find(b"\xff\xd9")) >= 0:
            jpeg, buf = buf[: end + 2], buf[end + 2 :]
            frame = jpeg


def stop_camera():
    if camera and camera.poll() is None:
        camera.send_signal(signal.SIGINT)
        try:
            camera.wait(5)
        except subprocess.TimeoutExpired:
            camera.kill()
            camera.wait()


def start_preview():
    global camera, frame
    frame = b""
    camera = subprocess.Popen(PREVIEW, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    threading.Thread(target=read_preview, args=(camera,), daemon=True).start()


def stamps(path):
    try:
        return [float(x) for x in path.with_suffix(".pts").read_text().split()
                if x[0].isdigit()]
    except (OSError, ValueError):
        return []


def start_recording():
    global camera, clip
    with lock:
        if clip:
            return
        stop_camera()
        CLIPS.mkdir(exist_ok=True)
        clip = CLIPS / time.strftime("%Y%m%d-%H%M%S")
        camera = subprocess.Popen(
            [*RECORD, "--save-pts", f"{clip}.pts", "-o", f"{clip}.h264"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        timer = threading.Timer(MAX_SECONDS, stop_recording, args=(clip,))
        timer.daemon = True
        timer.start()


def stop_recording(only=None):
    global clip, last
    with lock:
        if not clip or (only and only != clip):
            return
        stop_camera()
        v = stamps(clip)
        seconds = (v[-1] - v[0]) / 1000 if len(v) > 1 else 0
        fps = (len(v) - 1) / seconds if seconds else 0
        last = f"saved {clip.name}: {seconds:.0f} s at {fps:.0f} fps"
        clip = None
        start_preview()


def status():
    path = clip
    # "recording" only once video is really reaching the card
    video = path.with_suffix(".h264") if path else None
    size = video.stat().st_size if video and video.exists() else 0
    state = "idle" if not path else "recording" if size else "starting"
    return {"state": state, "bytes": size, "last": last}


PAGE = b"""<!doctype html><meta name=viewport content="width=device-width">
<title>Hermes camera</title>
<style>body{margin:0;background:#111;color:#fff;font:18px sans-serif}
img{width:100%;display:block}button{font:22px sans-serif;margin:8px;padding:14px 28px}
#s{margin:8px;padding:14px;border-radius:8px;background:#333;text-align:center}
#s.recording{background:#c00;font-weight:bold}#s.starting{background:#a60}p{margin:8px}</style>
<div id=s>connecting</div>
<button onclick="post('/record')">Record</button><button onclick="post('/stop')">Stop</button>
<p id=l></p><img id=v>
<script>
const get = u => fetch(u, {cache: 'no-store', signal: AbortSignal.timeout(8000)});
const post = u => fetch(u, {method: 'POST'});
const text = {idle: 'live view - not recording', starting: 'starting camera, wait...',
              recording: 'RECORDING - type now'};
let state = 'idle';
async function watch() {
  try {
    const j = await (await get('/status')).json();
    state = j.state; s.className = state; s.textContent = text[state];
    l.textContent = j.last || '';
  } catch (e) { s.className = ''; s.textContent = 'connection lost, retrying'; }
  setTimeout(watch, 300);
}
async function picture() {
  try {
    if (state == 'idle') {
      const r = await get('/frame.jpg');
      if (r.ok) {
        const old = v.src;
        v.src = URL.createObjectURL(await r.blob());
        if (old) URL.revokeObjectURL(old);
      }
    }
  } catch (e) {}
  setTimeout(picture, 80);
}
watch(); picture();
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
        if self.path.startswith("/frame.jpg"):
            self.reply("image/jpeg", frame, 200 if frame else 503)
        elif self.path == "/status":
            self.reply("application/json", json.dumps(status()).encode())
        else:
            self.reply("text/html", PAGE)

    def do_POST(self):
        if self.path == "/record":
            start_recording()
        elif self.path == "/stop":
            stop_recording()
        self.reply("application/json", json.dumps(status()).encode())

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    start_preview()
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
    try:
        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    finally:
        stop_camera()
