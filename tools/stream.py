"""Live camera view for aiming: run on the Pi, open http://hermes.local:8000 . Ctrl-C to stop."""
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CMD = ["rpicam-vid", "-n", "-t", "0", "--codec", "mjpeg", "--mode", "2304:1296",
       "--width", "1152", "--height", "648", "--framerate", "15",
       "--autofocus-mode", "continuous", "-o", "-"]

frame = b""


def read_camera(proc):
    global frame
    buf = b""
    while chunk := proc.stdout.read1(65536):
        buf += chunk
        while (end := buf.find(b"\xff\xd9")) >= 0:
            jpeg, buf = buf[: end + 2], buf[end + 2 :]
            frame = jpeg


PAGE = b"""<!doctype html><meta name=viewport content="width=device-width">
<title>Hermes camera</title><body style="margin:0;background:#111;color:#fff;font:16px sans-serif">
<img id=v style="width:100%"><p id=s>connecting</p><script>
async function tick() {
  try {
    const r = await fetch('/frame.jpg', {cache: 'no-store', signal: AbortSignal.timeout(3000)});
    if (!r.ok) throw 0;
    const old = v.src;
    v.src = URL.createObjectURL(await r.blob());
    if (old) URL.revokeObjectURL(old);
    s.textContent = 'live ' + new Date().toLocaleTimeString();
    setTimeout(tick, 60);
  } catch (e) {
    s.textContent = 'connection lost, retrying';
    setTimeout(tick, 1000);
  }
}
tick();
</script>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/frame.jpg"):
            kind, body = "image/jpeg", frame
        else:
            kind, body = "text/html", PAGE
        self.send_response(200 if body else 503)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    camera = subprocess.Popen(CMD, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    threading.Thread(target=read_camera, args=(camera,), daemon=True).start()
    try:
        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    finally:
        camera.terminate()
