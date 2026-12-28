#!/usr/bin/env python3
"""Tropfen-Sync-Server – winzig, nur Standardbibliothek. Speichert NUR verschlüsselte Tresore (er kennt kein Passwort).

   Am PC: Geräte-Sync → „Eigener Sync-Server“ → „Server auf diesem PC…“ (gui/serverdlg.py). Ohne Oberfläche, z. B. auf einem kleinen Rechner, der
   immer läuft (diese eine Datei genügt dafür):
     python syncserver.py --ordner ./sync-daten --token GEHEIM --port 8765        oder        tropfen sync-server --token GEHEIM
   In Tropfen: Ablageort „Eigener Sync-Server“, Adresse http://RECHNER:8765/meinname , Token GEHEIM.
   Ohne --token hört der Server nur auf diesem Rechner (127.0.0.1) – sonst könnte jeder im Netz die Tresore überschreiben.

   GET  /<name>  -> 200 + Tresor (ETag) | 404
   PUT  /<name>  -> 204 (If-Match / If-None-Match: * gegen gleichzeitiges Überschreiben, sonst 412)
   Über http:// geht das Token im Klartext über die Leitung; für das Internet gehört HTTPS davor: --https ADRESSE startet Caddy (data/caddy.py),
   das sich das Zertifikat selbst holt. Der Tresor selbst ist immer verschlüsselt."""
import argparse, hashlib, hmac, os, re, secrets, socket, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX = 8 << 20
LOCK = threading.Lock()


def make_handler(folder: str, token: str):
    class H(BaseHTTPRequestHandler):
        server_version = "TropfenSync/1"
        timeout = 30                                            # wer Daten ankündigt und nicht schickt, hält keine Verbindung ewig offen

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
            laenge = self.headers.get("Content-Length") or ""
            if not (laenge.isascii() and laenge.isdigit()): self.close_connection = True; return self._send(411 if not laenge else 400)
            n = int(laenge)
            if not 0 < n <= MAX: self.close_connection = True; return self._send(413)
            data = self.rfile.read(n)
            if len(data) != n: self.close_connection = True; return self._send(400)        # Verbindung brach mitten im Senden ab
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


def adressen() -> list:
    """IPv4-Adressen dieses Rechners im Heimnetz, die wahrscheinlichste zuerst."""
    aus = []
    try:                                                        # welche Adresse nähme er für das Internet? (UDP: es wird nichts gesendet)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s: s.connect(("192.0.2.1", 9)); aus.append(s.getsockname()[0])
    except OSError: pass
    try: aus += [x[4][0] for x in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    except OSError: pass
    return [a for a in dict.fromkeys(aus) if not a.startswith(("127.", "0.", "169.254."))]


class Server:
    """Der Server im Hintergrund eines Programms (Oberfläche): läuft bis ende()."""

    def __init__(self, ordner: str, token: str, port: int = 8765, nur_hier: bool = False):
        if not token: raise ValueError("Ohne Token könnte jeder im Netz die Tresore überschreiben.")
        os.makedirs(ordner, exist_ok=True)
        H = make_handler(os.path.abspath(ordner), token)
        H.log_message = lambda *a: None                         # keine Aufzeichnungen darüber, wer wann abgeglichen hat
        self.srv = ThreadingHTTPServer(("127.0.0.1" if nur_hier else "0.0.0.0", port), H); self.srv.daemon_threads = True
        self.port = self.srv.server_address[1]
        self.faden = threading.Thread(target=self.srv.serve_forever, name="Tropfen-Sync-Server", daemon=True); self.faden.start()

    def ende(self):
        self.srv.shutdown(); self.srv.server_close(); self.faden.join(5)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="sync-server", description="Tropfen-Sync-Server (speichert nur verschlüsselte Tresore)")
    ap.add_argument("--ordner", default="sync-daten")
    ap.add_argument("--token", default=os.environ.get("TROPFEN_SYNC_TOKEN", ""), help="Zugangs-Token (dringend empfohlen)")
    ap.add_argument("--host", default="", help="auf dieser Adresse hören (Standard: mit --token alle Netzwerke, ohne nur dieser Rechner)")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--https", default="", metavar="ADRESSE", help="deine Internet-Adresse, z. B. sync.example.org: startet Caddy davor (holt sich das Zertifikat selbst)")
    a = ap.parse_args(argv)
    os.makedirs(a.ordner, exist_ok=True)
    host = a.host or ("0.0.0.0" if a.token and not a.https else "127.0.0.1")        # hinter Caddy genügt der eigene Rechner
    if a.https and not a.token: ap.error("--https braucht auch --token: Sonst kann jeder im Internet deinen Tresor überschreiben.")
    if not a.token:
        print("Ohne --token ist der Server nur auf diesem Rechner erreichbar." if host == "127.0.0.1" else
              "Achtung: Ohne --token kann jeder im Netz die (verschlüsselten) Tresore lesen und überschreiben.")
    srv = ThreadingHTTPServer((host, a.port), make_handler(os.path.abspath(a.ordner), a.token))
    print(f"Tropfen-Sync-Server läuft auf http://{host}:{a.port}/<name>  – Ordner {os.path.abspath(a.ordner)}")
    if a.https:
        from tropfen.data import caddy
        c = caddy.Caddy(caddy.holen(caddy.standard_ordner(), print), a.https, srv.server_address[1]); print(f"HTTPS: {c.adresse}/<name>")
        try: srv.serve_forever()
        finally: c.ende()
    srv.serve_forever()


if __name__ == "__main__":
    main()
