"""Ressourcen-Schicht: Größen- und Zeitgrenzen (Budgets), Abbruch und Fortschritt von Aufträgen, Begrenzung der
   speicherharten Schlüsselableitungen (höchstens eine gleichzeitig) und Prüfung des freien Arbeitsspeichers.

   Aufträge (Encodieren, Decodieren, Dateien, Funk) laufen in einem Hintergrund-Thread. Er bekommt ein Job-Objekt
   (resources.running(job)); tief im Code melden checkpoint()/stage()/progress() Fortschritt und prüfen den Abbruch.
   Ohne laufenden Job sind diese Aufrufe wirkungslos – derselbe Code läuft also auch in Tests und Skripten."""
import collections, contextlib, sys, threading, time, zlib

from tropfen.errors import Cancelled

# ---------- Grenzen (als Modul-Attribute: Tests und Einstellungen dürfen sie ändern) ----------
MAX_WAV_BYTES = 512 << 20          # größere WAV-Dateien werden abgelehnt, bevor sie gelesen werden
MAX_TEXT_BYTES = 32 << 20          # Text-/Bits-Dateien beim „Laden…“
MAX_BUNDLE_BYTES = 1 << 20         # Schlüsselbund (.json) – echte Bünde sind < 2 KiB
MAX_BUNDLE_JSON = 256 << 10        # entpackter Inhalt eines Audio-Schlüsselbunds
MAX_SR = 384000
MAX_INPUT_CHARS = 16_000_000
MAX_SESSION_BYTES = 4 << 20        # größte Nutzlast einer Funk-Sitzung (mehrere OFDM-Rahmen, Fountain-Code)
MAX_FOUNTAIN_K = 512               # höchstens so viele Quellpakete je Sitzung (Rechenaufwand beim Zusammensetzen)
MAX_CTRL_BYTES = 8 << 10           # Steuer-/Berichtsrahmen (Kanaltest-Antwort, Auto-Rate)
MAX_LINK_BYTES = 256 << 30         # größte Datei über die Direktverbindung (im Datenstrom; Grenze ist die Sendezeit)
MAX_LINK_TEXT = 16 << 20           # größte Nachricht (Text) über die Direktverbindung
MAX_LINK_MEM = 64 << 20            # Übertragungen ohne Empfangsordner bleiben im Speicher (Tests, Skripte)
LINK_CHUNK = 32 << 10              # Direktverbindung: Klartext je verschlüsseltem Block
FILE_CHUNK = 1 << 20               # Datei-Container: Klartext je Block (1 MiB) – Dateien jeder Größe im Datenstrom
MAX_FILE_META = 64 << 10           # verschlüsselte Metadaten eines Datei-Containers
KDF_MEMORY = {"root": (125 + 128) << 20, "s3": (320 + 128) << 20}   # Spitzenbedarf der Ableitungen (Argon2id+scrypt)


def entpacken(daten: bytes, grenze: int) -> bytes:
    """zlib entpacken, aber höchstens grenze Byte: Ein paar KB können sonst zu vielen GB werden. ValueError, wenn es mehr wäre oder etwas fehlt."""
    z = zlib.decompressobj()
    try: aus = z.decompress(daten, grenze + 1)
    except zlib.error as e: raise ValueError(str(e)) from None
    if len(aus) > grenze or not z.eof: raise ValueError("entpackt zu groß oder unvollständig")
    return aus


# ---------- Abbruch und Fortschritt ----------
class Job:
    """Fortschritt + Abbruch eines Auftrags. Der Arbeits-Thread schreibt, der GUI-Thread liest (snapshot()).

       Plan: Liste (Schlüssel, erwartete Sekunden, Text) – daraus entstehen Fortschrittsbalken und Restzeit. Abschnitte,
       die nicht im Plan stehen, werden angehängt. Ein Abschnitt meldet entweder genaue Schritte (progress) oder läuft
       ohne Meldung (z. B. eine Argon2id-Ableitung in C) – dann schätzt snapshot() über die erwartete Dauer."""

    def __init__(self, plan=None, title: str = ""):
        self.title = title
        self.t0 = time.monotonic()
        self.weit = 0.0                              # größter bisher gezeigter Anteil
        self._flag = threading.Event()
        self._weiter = threading.Event(); self._weiter.set(); self._seit = None      # Pause: seit wann
        self._lock = threading.Lock()
        self.plan = [(k, max(float(e), 0.01), t) for k, e, t in (plan or [])]
        self.done = set()                       # abgeschlossene Plan-Schlüssel
        self.cur = None                         # (Schlüssel, Start, erwartet)
        self.frac = None                        # gemeldeter Anteil im aktuellen Abschnitt
        self.text = title
        self.actual = 0.0; self.expected_done = 0.0
        self._bytes = collections.deque(maxlen=64); self._summe = self._zuletzt = 0      # (Zeit, Byte bis dahin) der letzten Sekunden

    # Arbeits-Thread
    def cancel(self):
        self._flag.set(); self._weiter.set()

    def pause(self, an: bool):
        """Anhalten: Der Auftrag wartet beim nächsten Schritt, bis er weiterlaufen darf. Diese Zeit zählt weder zur Dauer noch zum Tempo."""
        with self._lock:
            if an and self._seit is None: self._seit = time.monotonic(); self._weiter.clear()
            elif not an and self._seit is not None:
                d = time.monotonic() - self._seit; self._seit = None; self.t0 += d; self._bytes.clear()
                if self.cur is not None: self.cur = (self.cur[0], self.cur[1] + d, self.cur[2])
                self._weiter.set()

    @property
    def pausiert(self) -> bool:
        return self._seit is not None

    @property
    def cancelled(self) -> bool:
        return self._flag.is_set()

    def check(self):
        self._weiter.wait()
        if self._flag.is_set():
            raise Cancelled("Abgebrochen.")

    def stage(self, key: str, text: str = None, expected: float = None):
        self.check()
        with self._lock:
            now = time.monotonic()
            self._close(now)
            if key in self.done:                     # Abschnitt wiederholt (z. B. zweites S3-Salt) -> neu anhängen
                n = 2
                while f"{key}#{n}" in self.done or any(p[0] == f"{key}#{n}" for p in self.plan): n += 1
                key = f"{key}#{n}"
            known = next((p for p in self.plan if p[0] == key), None)
            if known is None:
                known = (key, max(expected or 0.5, 0.01), text or key)
                self.plan.append(known)
            elif expected is not None:              # bessere Schätzung (z. B. gemessene KDF-Dauer)
                i = self.plan.index(known); known = (key, max(expected, 0.01), known[2]); self.plan[i] = known
            self.cur = (key, now, known[1]); self.frac = None
            self.text = text or known[2]

    def progress(self, frac: float, text: str = None, menge: int = None):
        """menge: so viele Byte dieses Abschnitts sind fertig – daraus wird das Tempo."""
        self.check()
        with self._lock:
            self.frac = min(max(float(frac), 0.0), 1.0)
            if text: self.text = text
            if menge is not None:
                self._summe += menge - self._zuletzt if menge >= self._zuletzt else menge; self._zuletzt = menge      # kleiner als eben: die nächste Datei
                jetzt = time.monotonic()
                if not self._bytes or jetzt - self._bytes[-1][0] >= 0.1: self._bytes.append((jetzt, self._summe))      # sonst reichten 64 Einträge bei schnellen Rechnern nur für Sekundenbruchteile

    def tempo(self):
        """Byte je Sekunde über die letzten paar Sekunden – None, solange es noch nichts zu sagen gibt."""
        with self._lock:
            jetzt = self._seit or time.monotonic(); l = [x for x in self._bytes if jetzt - x[0] < 5]
            return (l[-1][1] - l[0][1]) / (l[-1][0] - l[0][0]) if len(l) > 2 and l[-1][0] - l[0][0] > 0.5 else None

    def _close(self, now):
        if self.cur is not None:
            key, start, exp = self.cur
            self.done.add(key); self.actual += now - start; self.expected_done += exp
            self.cur = None

    def finish(self):
        with self._lock:
            self._close(time.monotonic())

    # GUI-Thread
    def snapshot(self):
        """(Anteil 0…1, Text, Restzeit in s oder None, vergangene Zeit)."""
        with self._lock:
            now = self._seit or time.monotonic()
            total = sum(e for _k, e, _t in self.plan) or 1.0
            done = sum(e for k, e, _t in self.plan if k in self.done)
            part = 0.0
            if self.cur is not None:
                key, start, exp = self.cur
                part = exp * (self.frac if self.frac is not None else min(0.95, (now - start) / exp))
            f = min(1.0, (done + part) / total)
            # (3.9.7) nie rückwärts: dauert eine Ableitung länger als gedacht (beschäftigter Rechner) oder kommt ein
            # Abschnitt dazu, wächst der Plan – der Balken bleibt dann stehen, statt zurückzuspringen
            f = self.weit = max(self.weit, f)
            elapsed = now - self.t0
            eta = None
            if f > 0.03:
                speed = (self.actual / self.expected_done) if self.expected_done > 0.5 else 1.0
                eta = max(0.0, (total - done - part) * min(max(speed, 0.2), 5.0))
                if f > 0.25: eta = 0.5 * eta + 0.5 * elapsed * (1 - f) / f     # Plan und Ist mischen
            return f, self.text, eta, elapsed


_tls = threading.local()


def current_job():
    return getattr(_tls, "job", None)


@contextlib.contextmanager
def running(job):
    """Setzt den Job für diesen Thread (verschachtelbar)."""
    prev = current_job(); _tls.job = job
    try:
        yield job
    finally:
        _tls.job = prev
        if job is not None: job.finish()


def checkpoint():
    j = current_job()
    if j is not None: j.check()


@contextlib.contextmanager
def bleibt(fertig=1, geloescht=0):
    """Bricht man hier drin ab, ist trotzdem schon etwas fertig und bleibt (Zahlen oder Funktionen dafür) – „Abgebrochen“ sagt es dann auch so."""
    try: yield
    except Cancelled as e:
        e.fertig += fertig() if callable(fertig) else fertig; e.geloescht += geloescht() if callable(geloescht) else geloescht
        raise


@contextlib.contextmanager
def teil(von: float, bis: float, name: str = ""):
    """Ein Stück eines größeren Auftrags (eine von vielen Dateien): Was darin Abschnitte und Fortschritt meldet, rückt den Balken nur zwischen
       von und bis weiter. name steht vor dem Text („3 von 10: Foto.jpg – Datei verschlüsseln“). Ein Stück im Stück zählt innerhalb des äußeren
       und behält dessen Namen."""
    from tropfen.i18n import t as _t                       # erst hier: resources liegt ganz unten und lädt sonst nichts
    vorher = getattr(_tls, "teil", None); a, b, satz = vorher or (0.0, 1.0, lambda text: text)
    _tls.teil = (a + von * (b - a), a + bis * (b - a), (lambda text: f"{name} – {_t(text)}") if name else satz)
    try: yield
    finally: _tls.teil = vorher


def stage(key: str, text: str = None, expected: float = None):
    j, t = current_job(), getattr(_tls, "teil", None)
    if j is None: return
    if t: j.progress(max(t[0], min(j.frac or 0.0, t[1])), t[2](text or key))
    else: j.stage(key, text, expected)


def progress(frac: float, text: str = None, menge: int = None):
    j, t = current_job(), getattr(_tls, "teil", None)
    if j is None: return
    if t: j.progress(t[0] + min(max(float(frac), 0.0), 1.0) * (t[1] - t[0]), t[2](text) if text else None, menge)
    else: j.progress(frac, text, menge)


def fmt_eta(seconds) -> str:
    if seconds is None: return ""
    s = int(round(seconds))
    return f"noch ≈ {s} s" if s < 90 else f"noch ≈ {s // 60} min {s % 60:02d} s"


# ---------- Speicherharte Ableitungen: höchstens eine gleichzeitig, Speicher vorher prüfen ----------
KDF_LOCK = threading.Lock()
KDF_TIMES = {"chain_root": 0.9, "chain_s3": 1.8, "chain_alt": 1.0}   # gemessene Dauer (gleitendes Mittel, s)


def available_memory():
    """Freier Arbeitsspeicher in Byte (Linux/Android, Windows, macOS) oder None, wenn unbekannt."""
    try:
        if sys.platform.startswith("linux") or sys.platform == "android":
            with open("/proc/meminfo") as f:
                for line in f:
                    if line.startswith("MemAvailable:"):
                        return int(line.split()[1]) * 1024
        elif sys.platform == "win32":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MS(); m.dwLength = ctypes.sizeof(MS)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                return int(m.ullAvailPhys)
        elif sys.platform == "darwin":
            import subprocess
            out = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=2).stdout
            page = 4096; free = 0
            for line in out.splitlines():
                if "page size of" in line: page = int(line.split("page size of")[1].split()[0])
                if line.startswith(("Pages free", "Pages inactive", "Pages speculative")):
                    free += int(line.split(":")[1].strip().rstrip("."))
            return free * page if free else None
    except Exception:
        return None
    return None


def ensure_memory(need: int, what: str):
    """Bricht mit klarer Meldung ab, wenn sicher zu wenig Speicher frei ist (statt Absturz/Auslagern)."""
    avail = available_memory()
    if avail is not None and avail < need:
        raise MemoryError(f"Zu wenig freier Arbeitsspeicher für {what}: nötig ≈ {need >> 20} MiB, frei ≈ {avail >> 20} MiB. "
                          "Andere Programme schließen und erneut versuchen.")


@contextlib.contextmanager
def kdf_slot(kind: str, key: str, text: str, mem: int):
    """Eine speicherharte Ableitung: wartet (abbrechbar) auf den einzigen Platz, prüft den Speicher, meldet den
       Abschnitt (Schlüssel key) mit der bisher gemessenen Dauer und lernt die tatsächliche Dauer dazu."""
    while not KDF_LOCK.acquire(timeout=0.2):
        checkpoint()
    try:
        checkpoint()
        ensure_memory(int(mem * 1.1), text)
        stage(key, text, KDF_TIMES.get(kind, 1.0))
        t = time.monotonic()
        yield
        dt = time.monotonic() - t
        KDF_TIMES[kind] = 0.7 * KDF_TIMES.get(kind, dt) + 0.3 * dt
    finally:
        KDF_LOCK.release()


# ---------------------------------------------------------------- Dateien, die jemand für einen Augenblick festhält
GEDULDIG = sys.platform.startswith("win")
GEDULD = (0.02, 0.05, 0.1, 0.2, 0.4, 0.8, 1.5)                                   # s zwischen den Versuchen, zusammen rund 3 s


def geduldig(tun, *pfade):
    """tun(*pfade) – os.replace, os.rename oder os.remove. Unter Windows halten Virenscanner und Suchdienst eine neue Datei oft für einen Augenblick
       fest, und Umbenennen oder Löschen scheitert mit „Zugriff verweigert“. Ein paar Versuche später geht es; sonst kommt der Fehler wie immer."""
    for warte in GEDULD if GEDULDIG else ():
        try: return tun(*pfade)
        except PermissionError: time.sleep(warte)
    return tun(*pfade)
