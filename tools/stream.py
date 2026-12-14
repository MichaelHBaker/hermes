"""Live camera view for aiming: run on the Pi, open http://hermes.local:8000 . Ctrl-C to stop."""
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CMD = ["rpicam-vid", "-n", "-t", "0", "--codec", "mjpeg", "--mode", "2304:1296",
       "--width", "1152", "--height", "648", "--framerate", "15",
       "--autofocus-mode", "continuous", "-o", "-"]

frame = b""
new_frame = threading.Condition()


def read_camera(proc):
    global frame
    buf = b""
    while chunk := proc.stdout.read1(65536):
        buf += chunk
        while (end := buf.find(b"\xff\xd9")) >= 0:
            jpeg, buf = buf[: end + 2], buf[end + 2 :]
            with new_frame:
                frame = jpeg
                new_frame.notify_all()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=f")
        self.end_headers()
        try:
            while True:
                with new_frame:
                    new_frame.wait()
                    jpeg = frame
                self.wfile.write(b"--f\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n"
                                 % len(jpeg) + jpeg + b"\r\n")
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
