#!/usr/bin/env python3
"""Tropfen-Sync-Server – winzig, nur Standardbibliothek. Speichert NUR verschlüsselte Tresore (er kennt kein Passwort).

   python tools/sync_server.py --ordner ./sync-daten --token GEHEIM --port 8765
   In Tropfen: Sync-Ort „Eigener Server“, Adresse http://RECHNER:8765/meinname , Token GEHEIM.

   GET  /<name>  -> 200 + Tresor (ETag) | 404
   PUT  /<name>  -> 204 (If-Match / If-None-Match: * gegen gleichzeitiges Überschreiben, sonst 412)
   Für Zugriff aus dem Internet einen Reverse-Proxy mit HTTPS davorsetzen (Caddy, nginx) – das Token geht sonst
   im Klartext über die Leitung. Der Tresor selbst bleibt auch dann verschlüsselt."""
import argparse, hashlib, hmac, os, re, secrets, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX = 8 << 20
LOCK = threading.Lock()


def make_handler(folder: str, token: str):
    class H(BaseHTTPRequestHandler):
        server_version = "TropfenSync/1"

        def _ok(self):
            if not token: return True
            got = self.headers.get("Authorization", "")
            return hmac.compare_digest(got.encode(), f"Bearer {token}".encode())

        def _path(self):
            name = self.path.split("?", 1)[0].strip("/")
            if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", name) or name.startswith("."): return None
            p = os.path.normpath(os.path.join(folder, name + ".trps"))
            return p if p.startswith(os.path.join(folder, "")) else None        # doppelt genäht: nie aus dem Ordner heraus

        def _cors(self):
            # Browser (Tropfen Web / Erweiterung) dürfen zugreifen – der Tresor ist ohnehin verschlüsselt, das Token schützt
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, PUT, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, If-Match, If-None-Match")
            self.send_header("Access-Control-Expose-Headers", "ETag")

        def do_OPTIONS(self):
            self.send_response(204); self._cors(); self.send_header("Content-Length", "0"); self.end_headers()

        def _send(self, code, body=b"", etag=None):
            self.send_response(code)
            self._cors()
            if etag: self.send_header("ETag", etag)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if body: self.wfile.write(body)

        def do_GET(self):
            p = self._path()
            if not self._ok(): return self._send(401)
            if not p: return self._send(400)
            try:
                with open(p, "rb") as f: data = f.read()
            except FileNotFoundError:
                return self._send(404)
            self._send(200, data, '"' + hashlib.sha256(data).hexdigest()[:32] + '"')

        def do_PUT(self):
            p = self._path()
            if not self._ok(): return self._send(401)
            if not p: return self._send(400)
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > MAX: return self._send(413)
            data = self.rfile.read(n)
            with LOCK:
                cur = None
                try:
                    with open(p, "rb") as f: cur = f.read()
                except FileNotFoundError:
                    pass
                etag = '"' + hashlib.sha256(cur).hexdigest()[:32] + '"' if cur is not None else None
                im, inm = self.headers.get("If-Match"), self.headers.get("If-None-Match")
                if (im and im != etag) or (inm == "*" and cur is not None): return self._send(412)
                tmp = p + "." + secrets.token_hex(4) + ".tmp"
                with open(tmp, "wb") as f: f.write(data); f.flush(); os.fsync(f.fileno())
                os.replace(tmp, p)
            self._send(204, etag='"' + hashlib.sha256(data).hexdigest()[:32] + '"')

        def log_message(self, fmt, *args):
            print("%s %s" % (self.address_string(), fmt % args))

    return H


def main():
    ap = argparse.ArgumentParser(description="Tropfen-Sync-Server (speichert nur verschlüsselte Tresore)")
    ap.add_argument("--ordner", default="sync-daten")
    ap.add_argument("--token", default=os.environ.get("TROPFEN_SYNC_TOKEN", ""), help="Zugangs-Token (dringend empfohlen)")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    os.makedirs(a.ordner, exist_ok=True)
    if not a.token: print("Achtung: Ohne --token kann jeder im Netz die (verschlüsselten) Tresore lesen und überschreiben.")
    srv = ThreadingHTTPServer((a.host, a.port), make_handler(os.path.abspath(a.ordner), a.token))
    print(f"Tropfen-Sync-Server läuft auf http://{a.host}:{a.port}/<name>  – Ordner {os.path.abspath(a.ordner)}")
    srv.serve_forever()


if __name__ == "__main__":
    main()
