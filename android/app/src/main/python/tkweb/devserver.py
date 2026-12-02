"""tkweb – kleiner HTTP-Server für Tests am PC: liefert die Oberfläche (assets/web) aus, sendet Änderungen per
   Server-Sent Events (/stream) und nimmt Ereignisse an (POST /ev). Nur für Entwicklung und automatische Tests."""
import json, os, queue, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import tkweb

_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
          ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png"}


class DevTransport:
    def __init__(self):
        self.q = None
        self.lock = threading.Lock()
        self.log = None                       # optional: Liste aller gesendeten Nachrichten (Tests)

    def attach(self):
        with self.lock:
            self.q = queue.Queue()
            return self.q

    def send(self, text):
        if self.log is not None: self.log.append(text)
        with self.lock:
            q = self.q
        if q is not None: q.put(text)


def serve(web_dir, port=0, host="127.0.0.1"):
    tr = DevTransport()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/stream":
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                q = tr.attach()
                try:
                    self.wfile.write(b": ok\n\n"); self.wfile.flush()
                    while True:
                        try:
                            msg = q.get(timeout=15)
                        except queue.Empty:
                            self.wfile.write(b": ping\n\n"); self.wfile.flush(); continue
                        self.wfile.write(b"data: " + msg.encode("utf-8") + b"\n\n"); self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    return
            if path == "/": path = "/index.html"
            f = os.path.normpath(os.path.join(web_dir, path.lstrip("/")))
            if not f.startswith(os.path.abspath(web_dir)) or not os.path.isfile(f):
                self.send_error(404); return
            data = open(f, "rb").read()
            self.send_response(200)
            self.send_header("Content-Type", _TYPES.get(os.path.splitext(f)[1], "application/octet-stream"))
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n).decode("utf-8")
            if self.path.startswith("/ev"):
                tkweb.post(body)
            self.send_response(204); self.end_headers()

    srv = ThreadingHTTPServer((host, port), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, name="tkweb-dev", daemon=True).start()
    tkweb.set_transport(tr)
    return srv, tr
