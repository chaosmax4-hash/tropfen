"""Übertragungs-Schicht: LDPC-Fehlerkorrektur (IRA-Code, Sum-Product- und Min-Sum-Decoder)."""
import hashlib, math
from functools import lru_cache
from tropfen import resources
from tropfen.deps import np

LDPC_METHODS = {"sp": "Genau (Sum-Product)", "layered": "Schnell (Layered, mit Genau-Nachlauf)"}


# ---------- LDPC: systematischer IRA-Code, deterministisch konstruiert, Sum-Product-Dekodierer (gleichzeitig oder schichtweise) ----------
class _ShakeU32:
    """Deterministischer Zahlenstrom (SHAKE256) – identisch auf jeder Plattform und numpy-Version."""

    def __init__(self, seed: bytes):
        self.seed = seed; self.ctr = 0; self.buf = b""; self.pos = 0

    def u32(self) -> int:
        if self.pos + 4 > len(self.buf):
            self.buf = hashlib.shake_256(self.seed + self.ctr.to_bytes(8, "big")).digest(4096)
            self.ctr += 1; self.pos = 0
        v = int.from_bytes(self.buf[self.pos:self.pos + 4], "big"); self.pos += 4
        return v


class IRALDPC:
    """Systematischer IRA-LDPC-Code (n, k): H = [H_s | H_p], H_p = Treppe (Akkumulator) -> Kodieren in O(n).
       H_s: jede Informationsspalte hat `wcol` Einsen, Zeilen gleichmäßig belastet, KEINE 4er-Zyklen (zwei
       Spalten teilen höchstens eine Zeile, auch nicht mit der Treppe). Konstruktion aus einem SHAKE256-Strom."""

    def __init__(self, n: int, k: int, wcol: int = 4):
        self.n, self.k, self.m = n, k, n - k
        m = self.m
        rnd = _ShakeU32(b"Tropfen/LDPC/IRA/v1|" + f"{n}|{k}|{wcol}|".encode())
        deg = np.zeros(m, dtype=np.int64)
        used = set((i, i + 1) for i in range(m - 1))                 # Zeilenpaare der Treppe
        idx = np.arange(m, dtype=np.int64)
        ev, ec = [], []
        for c in range(k):
            chosen = []
            for _ in range(wcol):
                a = rnd.u32() % m
                while math.gcd(a, m) != 1 or a == 0:
                    a = (a + 1) % m
                b = rnd.u32() % m
                key = deg * m + (idx * a + b) % m                     # erst wenig belastete Zeilen, dann pseudozufällig
                for r in np.argsort(key, kind="stable"):
                    r = int(r)
                    if r in chosen or any((min(r, q), max(r, q)) in used for q in chosen): continue
                    chosen.append(r); break
                else:
                    raise RuntimeError("LDPC-Konstruktion: keine Zeile frei")
            for i in range(len(chosen)):
                for j in range(i + 1, len(chosen)):
                    used.add((min(chosen[i], chosen[j]), max(chosen[i], chosen[j])))
            for r in chosen:
                deg[r] += 1; ev.append(c); ec.append(r)
        for j in range(m):                                            # Paritätsspalte j: Zeilen j und j+1
            ev.append(k + j); ec.append(j)
            if j + 1 < m: ev.append(k + j); ec.append(j + 1)
        ev = np.array(ev, dtype=np.int64); ec = np.array(ec, dtype=np.int64)
        o = np.lexsort((ev, ec))                                      # Kanten nach Prüfgleichung sortiert
        self.e_var, self.e_chk = ev[o], ec[o]
        self.c_start = np.flatnonzero(np.r_[True, self.e_chk[1:] != self.e_chk[:-1]])
        self.v_perm = np.argsort(self.e_var, kind="stable")           # Umordnung nach Variable
        self.v_start = np.flatnonzero(np.r_[True, self.e_var[self.v_perm][1:] != self.e_var[self.v_perm][:-1]])
        sm = self.e_var < k                                           # systematische Kanten (für den Kodierer)
        self.s_var, s_chk = self.e_var[sm], self.e_chk[sm]
        self.s_start = np.flatnonzero(np.r_[True, s_chk[1:] != s_chk[:-1]])
        self.s_rows = s_chk[self.s_start]

    def encode(self, s):
        """s: (B, k) Bits 0/1 -> (B, n) Codewörter (in Blöcken, damit große Nachrichten wenig Speicher brauchen)."""
        s = np.atleast_2d(np.asarray(s, dtype=np.uint8))
        out = np.empty((s.shape[0], self.n), dtype=np.uint8)
        for a in range(0, s.shape[0], 256):
            blk = s[a:a + 256].astype(np.int64)
            t = np.zeros((blk.shape[0], self.m), dtype=np.int64)
            t[:, self.s_rows] = np.add.reduceat(blk[:, self.s_var], self.s_start, axis=1) & 1
            out[a:a + 256, :self.k] = blk
            out[a:a + 256, self.k:] = np.cumsum(t, axis=1) & 1        # Akkumulator: p_i = t_i xor p_{i-1}
        return out

    def syndrome_ok(self, hard):
        return ~np.any(np.add.reduceat(hard[:, self.e_var].astype(np.int64), self.c_start, axis=1) & 1, axis=1)

    # ---------- Dekodieren: dichte Darstellung (Prüfgleichung × Platz), float32 ----------
    def _dense(self):
        """Dichte Index-Tabellen (einmal je Code): rows (m, dc) Variablen je Prüfgleichung (n = Platzhalter),
           var (n, dv) Positionen der Nachrichten je Variable (m·dc = Null), Schichten für den Layered-Ablauf."""
        if getattr(self, "_dn", None) is not None: return self._dn
        n, m = self.n, self.m
        ev, ec = self.e_var, self.e_chk
        dc = int(np.bincount(ec, minlength=m).max())
        rows = np.full((m, dc), n, dtype=np.int64)
        pos = np.zeros(m, dtype=np.int64)
        flat = np.empty(ev.size, dtype=np.int64)
        for e in range(ev.size):
            c = ec[e]; rows[c, pos[c]] = ev[e]; flat[e] = c * dc + pos[c]; pos[c] += 1
        dv = int(np.bincount(ev, minlength=n).max())
        var = np.full((n, dv), m * dc, dtype=np.int64)
        vp = np.zeros(n, dtype=np.int64)
        for e in range(ev.size):
            v = ev[e]; var[v, vp[v]] = flat[e]; vp[v] += 1
        mask = rows < n
        color, used = -np.ones(m, dtype=np.int64), []          # Schichten: keine gemeinsame Variable je Schicht
        for r in range(m):
            vs = set(int(v) for v in rows[r] if v < n)
            for li, u in enumerate(used):
                if not (vs & u): color[r] = li; u |= vs; break
            else:
                color[r] = len(used); used.append(set(vs))
        layers = [(np.flatnonzero(color == li),) for li in range(len(used))]
        layers = [(R, rows[R], mask[R]) for (R,) in layers]
        self._dn = (rows, var, mask, dc, layers)
        return self._dn

    @staticmethod
    def _check_update(v2c, mk):
        """Prüfknoten-Update Sum-Product (phi-Form, genau) auf (B, Zeilen, dc); Platzhalter -> 0."""
        a = np.clip(np.abs(v2c), 1e-7, 30.0)
        phi = -np.log(np.tanh(a * 0.5))
        mag = -np.log(np.tanh(np.clip(phi.sum(2, keepdims=True) - phi, 1e-7, 30.0) * 0.5))
        neg = v2c < 0
        par = ((neg & mk).sum(2, dtype=np.int16, keepdims=True) & 1).astype(bool)
        return np.where(mk, np.where(par ^ neg, -mag, mag), 0).astype(np.float32)

    def _syndrome_dense(self, post, rows, mask):
        return ~(((post[:, rows] < 0) & mask[None]).sum(2, dtype=np.int16) & 1).any(1)

    def _flooding(self, L, iters):
        rows, var, mask, dc, _lay = self._dense()
        n, m = self.n, self.m
        B = L.shape[0]
        post = np.concatenate([L, np.full((B, 1), 30.0, np.float32)], axis=1)
        c2v = np.zeros((B, m, dc), np.float32)
        out_post = np.empty((B, n), np.float32); out_ok = np.zeros(B, bool); act = np.arange(B)
        mk = mask[None]
        zero = np.zeros((B, 1), np.float32)
        for it in range(iters + 1):
            resources.checkpoint()
            done = self._syndrome_dense(post, rows, mask)
            if done.any():
                out_post[act[done]] = post[done, :n]; out_ok[act[done]] = True
                keep = ~done; act, post, c2v, L, zero = act[keep], post[keep], c2v[keep], L[keep], zero[keep]
                if not act.size: break
            if it == iters: break
            c2v = self._check_update(post[:, rows] - c2v, mk)
            vsum = np.concatenate([c2v.reshape(act.size, -1), zero], axis=1)[:, var].sum(2)
            post = np.concatenate([L + vsum, np.full((act.size, 1), 30.0, np.float32)], axis=1)
        if act.size: out_post[act] = post[:, :n]
        return out_ok, out_post

    def _layered(self, L, iters):
        rows, var, mask, dc, layers = self._dense()
        n, m = self.n, self.m
        B = L.shape[0]
        post = np.concatenate([L, np.full((B, 1), 30.0, np.float32)], axis=1)
        c2v = np.zeros((B, m, dc), np.float32)
        out_post = np.empty((B, n), np.float32); out_ok = np.zeros(B, bool); act = np.arange(B)
        for it in range(iters + 1):
            resources.checkpoint()
            done = self._syndrome_dense(post, rows, mask)
            if done.any():
                out_post[act[done]] = post[done, :n]; out_ok[act[done]] = True
                keep = ~done; act, post, c2v = act[keep], post[keep], c2v[keep]
                if not act.size: break
            if it == iters: break
            for R, idx, mk in layers:                       # Schicht für Schicht: sofort aktualisierte Werte nutzen
                v2c = post[:, idx] - c2v[:, R]
                new = self._check_update(v2c, mk[None])
                c2v[:, R] = new
                post[:, idx] = v2c + new
                post[:, n] = 30.0
        if act.size: out_post[act] = post[:, :n]
        return out_ok, out_post

    def decode(self, llr, iters: int = 60, method: str = "sp"):
        """Dekodiert mit Frühabbruch je Codewort. llr: (B, n), positiv = Bit 0.
           method "sp": Sum-Product, alle Prüfgleichungen gleichzeitig (genau; Grundlage der Kalibrierung).
           method "layered": Sum-Product Schicht für Schicht (konvergiert in etwa halb so vielen Durchläufen,
           ≈ 1,6–3× schneller); Codewörter, die dabei nicht aufgehen, laufen danach noch einmal genau – so geht keine
           Empfindlichkeit verloren. (Min-Sum bringt in numpy keine Zeit, daher nicht angeboten.)
           Rückgabe (Bits (B, n), ok (B,), A-posteriori-LLR (B, n))."""
        L_all = np.atleast_2d(np.asarray(llr, dtype=np.float32))
        B = L_all.shape[0]
        ok_all = np.zeros(B, bool); post_all = L_all.copy()
        if method not in ("sp", "layered"):
            raise ValueError(f"LDPC: unbekanntes Verfahren {method!r}")
        for a in range(0, B, 128):
            L = L_all[a:a + 128]
            if method == "layered":
                ok, post = self._layered(L.copy(), min(iters, 30))
                rest = np.flatnonzero(~ok)
                if rest.size:
                    ok2, post2 = self._flooding(L[rest].copy(), iters)
                    ok[rest] = ok2; post[rest] = post2
            else:
                ok, post = self._flooding(L.copy(), iters)
            ok_all[a:a + 128] = ok; post_all[a:a + 128] = post
        return (post_all < 0).astype(np.uint8), ok_all, post_all


@lru_cache(maxsize=8)
def ldpc_code(n: int, k: int, wcol: int = 4) -> IRALDPC:
    return IRALDPC(n, k, wcol)
