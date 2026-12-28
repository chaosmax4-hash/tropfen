"""Ton des Live-Funks mitschneiden (3.9.7) – zur Fehlersuche, wenn eine Verbindung nicht klappt.

   Eine WAV-Datei mit zwei Kanälen: links alles, was Tropfen gehört hat, rechts, was es zur selben Zeit gesendet hat. Geschrieben wird laufend,
   auch nach einem Absturz ist die Datei bis dahin brauchbar. Nach MAX_S ist Schluss, damit niemand aus Versehen die Festplatte füllt."""
import threading, wave

import numpy as np

MAX_S = 1800


class Mitschnitt:
    def __init__(self, pfad: str, fs: int, max_s: float = MAX_S):
        self.pfad, self.fs, self.rest = pfad, int(fs), int(max_s * fs)
        self.n, self.fehler, self._warten, self._sperre = 0, "", np.zeros(0, np.int16), threading.Lock()
        self.w = wave.open(pfad, "wb"); self.w.setnchannels(2); self.w.setsampwidth(2); self.w.setframerate(self.fs)

    @staticmethod
    def _pcm(x) -> np.ndarray:
        return np.round(np.clip(np.nan_to_num(np.asarray(x, np.float64)), -1.0, 1.0) * 32767).astype(np.int16)

    def gesendet(self, signal):
        """Diese Sendung beginnt jetzt (rechter Kanal)."""
        with self._sperre: self._warten = np.concatenate([self._warten, self._pcm(signal)])

    def gehoert(self, block):
        """Der nächste Block vom Eingang (linker Kanal) – er gibt die Zeit vor."""
        with self._sperre:
            if self.w is None: return
            links = self._pcm(block)[:self.rest]; rechts, self._warten = self._warten[:len(links)], self._warten[len(links):]
            stereo = np.zeros((len(links), 2), np.int16); stereo[:, 0] = links; stereo[:len(rechts), 1] = rechts
            try: self.w.writeframes(stereo.tobytes())                 # schreibt auch jedes Mal die Länge in den Kopf
            except (OSError, ValueError) as e: self.fehler = str(e) or type(e).__name__; self._zu(); return
            self.n += len(links); self.rest -= len(links)
            if self.rest <= 0: self._zu()

    @property
    def offen(self) -> bool: return self.w is not None

    @property
    def sekunden(self) -> float: return self.n / self.fs

    def _zu(self):
        w, self.w = self.w, None
        if w is not None:
            try: w.close()
            except (OSError, ValueError) as e: self.fehler = self.fehler or str(e)

    def zu(self):
        with self._sperre: self._zu()
