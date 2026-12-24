"""tkweb – Inhaltsmodell des Text-Widgets (Indizes wie Tk: „Zeile.Spalte“, end, end-1c, Marken, Tags)."""
import bisect, re
from tkweb import core
from tkweb.base import Event, norm_seq
from tkweb.core import RT, TclError, jsonable, mark, queue_msg

_UNITS_CHARS = ("c", "ch", "cha", "char", "chars", "i", "in", "ind", "indi", "indic", "indice", "indices")
_UNITS_LINES = ("l", "li", "lin", "line", "lines")
_MOD_RE = re.compile(r"\s*(?:([+-])\s*(\d+)\s*(?:display\s+|any\s+)?([a-z]*)|(linestart|lineend|wordstart|wordend))",
                     re.I)
_BASE_RE = re.compile(r"\s*(@-?\d+,-?\d+|-?\d+\.(?:\d+|end)|[^\s+\-]+)")


class TextModel:
    def _text_init(self):
        self._s = ""                      # Inhalt OHNE den abschließenden Zeilenumbruch von Tk
        self._tags = {}                   # Tag -> [[a, b), …] sortiert, disjunkt
        self._tagconf = {}                # Tag -> Optionen
        self._tagorder = []               # Priorität (zuletzt angelegt = höchste)
        self._tagbinds = {}               # Tag -> {Folge: Funktion} (Klick auf eine Textstelle)
        self._marks = {"insert": 0, "current": 0}
        self._gravity = {}
        self._chg = None                  # None | "full" | [(text, tags), …] (nur Anhängen)
        self._seq = 0
        self._starts = None

    # ------------------------------------------------------------ Indizes
    def _v_len(self):
        return len(self._s) + 1

    def _line_starts(self):
        if self._starts is None:
            v = self._s + "\n"
            st = [0]
            i = v.find("\n")
            while i != -1:
                st.append(i + 1)
                i = v.find("\n", i + 1)
            self._starts = st                       # letzter Eintrag = len(v) (Zeile N+1 = „end“)
        return self._starts

    def _lc(self, off):
        st = self._line_starts()
        ln = bisect.bisect_right(st, off) - 1
        return ln + 1, off - st[ln]

    def _off_lc(self, line, col):
        st = self._line_starts()
        nlines = len(st) - 1                        # Zeilen mit Zeilenende
        if line < 1: return 0
        if line > nlines: return self._v_len()
        start = st[line - 1]; end = st[line] - 1     # Position des Zeilenumbruchs
        if col == "end": return end
        return min(start + max(0, int(col)), end)

    def _parse(self, index):
        if isinstance(index, (int, float)) and not isinstance(index, bool):
            index = str(index)
        if hasattr(index, "string"): index = index.string
        s = str(index)
        m = _BASE_RE.match(s)
        if not m: raise TclError(f'bad text index "{s}"')
        base = m.group(1); rest = s[m.end():]
        n = self._v_len()
        if base.startswith("@"):
            off = n - 1
        elif re.match(r"^-?\d+\.(\d+|end)$", base):
            ln, col = base.split(".")
            off = self._off_lc(int(ln), "end" if col == "end" else int(col))
        elif base == "end":
            off = n
        elif base in self._marks:
            off = self._marks[base]
        elif base.endswith(".first") or base.endswith(".last"):
            tag, _, which = base.rpartition(".")
            rng = self._tags.get(tag)
            if not rng: raise TclError(f'text doesn\'t contain any characters tagged with "{tag}"')
            off = rng[0][0] if which == "first" else rng[-1][1]
        else:
            raise TclError(f'bad text index "{s}"')
        pos = 0
        while pos < len(rest):
            mm = _MOD_RE.match(rest, pos)
            if not mm or mm.end() == pos:
                if rest[pos:].strip() == "": break
                raise TclError(f'bad text index "{s}"')
            pos = mm.end()
            if mm.group(4):
                w = mm.group(4).lower(); ln, col = self._lc(min(off, n - 1))
                if w == "linestart": off = self._off_lc(ln, 0)
                elif w == "lineend": off = self._off_lc(ln, "end")
                elif w == "wordstart":
                    v = self._s + "\n"
                    while off > 0 and (v[off - 1].isalnum() or v[off - 1] == "_"): off -= 1
                elif w == "wordend":
                    v = self._s + "\n"
                    while off < len(v) - 1 and (v[off].isalnum() or v[off] == "_"): off += 1
                continue
            sign = 1 if mm.group(1) == "+" else -1
            cnt = int(mm.group(2)); unit = (mm.group(3) or "c").lower()
            if unit in _UNITS_LINES:
                ln, col = self._lc(min(off, n - 1))
                off = self._off_lc(max(1, ln + sign * cnt), col)
            elif unit in _UNITS_CHARS or unit == "":
                off = off + sign * cnt
            else:
                raise TclError(f'bad text index "{s}"')
            off = max(0, min(off, n))
        return max(0, min(off, n))

    def index(self, index):
        ln, col = self._lc(self._parse(index))
        return f"{ln}.{col}"

    def compare(self, index1, op, index2):
        a, b = self._parse(index1), self._parse(index2)
        return {"<": a < b, "<=": a <= b, "==": a == b, ">=": a >= b, ">": a > b, "!=": a != b}[op]

    # ------------------------------------------------------------ Lesen/Schreiben
    def get(self, index1, index2=None):
        v = self._s + "\n"
        a = self._parse(index1)
        b = a + 1 if index2 is None else self._parse(index2)
        if b <= a: return ""
        return v[a:b]

    def _tags_at(self, off):
        out = []
        for t, rng in self._tags.items():
            for a, b in rng:
                if a <= off < b: out.append(t); break
        return out

    def insert(self, index, chars, *args):
        if self._disabled(): return
        p = min(self._parse(index), len(self._s))
        pairs = []
        if args:
            pairs.append((str(chars), self._taglist(args[0])))
            rest = list(args[1:])
            while rest:
                c = rest.pop(0); tg = self._taglist(rest.pop(0)) if rest else []
                pairs.append((str(c), tg))
        else:
            common = [t for t in self._tags_at(p - 1) if t in self._tags_at(p)] if p > 0 else []
            pairs.append((str(chars), common))
        at_end = p == len(self._s)
        for text, tags in pairs:
            if not text: continue
            self._do_insert(p, text, tags)
            p += len(text)
        if at_end and self._chg != "full":
            if self._chg is None: self._chg = []
            self._chg.extend((t, tg) for t, tg in pairs if t)
        else:
            self._chg = "full"
        self._text_changed()

    def _taglist(self, tags):
        if tags is None or tags == "" or tags == (): return []
        if isinstance(tags, str): return tags.split()
        return [str(t) for t in tags]

    def _do_insert(self, p, text, tags):
        n = len(text)
        self._s = self._s[:p] + text + self._s[p:]
        self._starts = None
        for t, rng in list(self._tags.items()):
            new = []
            for a, b in rng:
                if b <= p: new.append([a, b])
                elif a >= p: new.append([a + n, b + n])
                else: new.append([a, p]); new.append([p + n, b + n])
            self._tags[t] = new
        for t in tags: self._add_range(t, p, p + n)
        for name, off in self._marks.items():
            if off > p or (off == p and self._gravity.get(name, "right") == "right"):
                self._marks[name] = off + n

    def delete(self, index1, index2=None):
        if self._disabled(): return
        a = min(self._parse(index1), len(self._s))
        b = a + 1 if index2 is None else self._parse(index2)
        if b > len(self._s):
            # wie Tk (tkText.c): der letzte Zeilenumbruch bleibt; beginnt der Bereich am Zeilenanfang, fällt
            # stattdessen der Umbruch davor weg (es wird eine gerade Zahl von Zeilen gelöscht)
            b = len(self._s)
            if b > a > 0 and self._s[a - 1] == "\n": a -= 1
        if b <= a: return
        n = b - a
        self._s = self._s[:a] + self._s[b:]
        self._starts = None

        def mp(x):
            return x if x <= a else (a if x <= b else x - n)
        for t, rng in list(self._tags.items()):
            self._tags[t] = [[mp(x), mp(y)] for x, y in rng if mp(y) > mp(x)]
        for name in self._marks: self._marks[name] = mp(self._marks[name])
        self._chg = "full"
        self._text_changed()

    def replace(self, index1, index2, chars, *args):
        a = self.index(index1)
        self.delete(index1, index2)
        self.insert(a, chars, *args)

    def count(self, index1, index2, *options):
        a, b = self._parse(index1), self._parse(index2)
        if "lines" in options: return (self._lc(b)[0] - self._lc(a)[0],)
        return (b - a,)

    def search(self, pattern, index, stopindex=None, forwards=None, backwards=None, exact=None, regexp=None,
               nocase=None, count=None, elide=None):
        v = self._s + "\n"; a = self._parse(index)
        end = self._parse(stopindex) if stopindex else len(v)
        flags = re.I if nocase else 0
        rx = re.compile(pattern if regexp else re.escape(pattern), flags)
        if backwards:
            found = None
            for m in rx.finditer(v, 0, a):
                found = m
            m = found
        else:
            m = rx.search(v, a, end)
        if not m: return ""
        if count is not None:
            try: count.set(m.end() - m.start())
            except Exception: pass
        ln, col = self._lc(m.start())
        return f"{ln}.{col}"

    def dump(self, *a, **kw):
        return []

    # ------------------------------------------------------------ Tags
    def _add_range(self, tag, a, b):
        if b <= a: return
        rng = self._tags.setdefault(tag, [])
        if tag not in self._tagorder: self._tagorder.append(tag)
        rng.append([a, b]); rng.sort()
        merged = []
        for x, y in rng:
            if merged and x <= merged[-1][1]: merged[-1][1] = max(merged[-1][1], y)
            else: merged.append([x, y])
        self._tags[tag] = merged

    def tag_add(self, tagName, index1, *args):
        idx = [index1] + list(args)
        if len(idx) % 2: idx.append(None)
        for i in range(0, len(idx), 2):
            a = self._parse(idx[i]); b = a + 1 if idx[i + 1] is None else self._parse(idx[i + 1])
            self._add_range(str(tagName), a, b)
        self._chg = "full"; self._text_changed(notify=False)

    def tag_remove(self, tagName, index1=None, index2=None):
        a = 0 if index1 is None else self._parse(index1)
        b = self._v_len() if index2 is None and index1 is None else (a + 1 if index2 is None else self._parse(index2))
        rng = self._tags.get(str(tagName), [])
        new = []
        for x, y in rng:
            if y <= a or x >= b: new.append([x, y]); continue
            if x < a: new.append([x, a])
            if y > b: new.append([b, y])
        self._tags[str(tagName)] = new
        self._chg = "full"; self._text_changed(notify=False)

    def tag_delete(self, *tagNames):
        for t in tagNames:
            self._tags.pop(str(t), None); self._tagconf.pop(str(t), None)
            if str(t) in self._tagorder: self._tagorder.remove(str(t))
        self._chg = "full"; self._text_changed(notify=False); mark(self)

    def tag_names(self, index=None):
        if index is None: return tuple(self._tagorder)
        return tuple(self._tags_at(self._parse(index)))

    def tag_ranges(self, tagName):
        out = []
        for a, b in self._tags.get(str(tagName), []):
            out.append(self.index(f"1.0+{a}c")); out.append(self.index(f"1.0+{b}c"))
        return tuple(out)

    def tag_nextrange(self, tagName, index1, index2=None):
        a = self._parse(index1); b = self._v_len() if index2 is None else self._parse(index2)
        for x, y in self._tags.get(str(tagName), []):
            if x >= a and x < b: return (self.index(f"1.0+{x}c"), self.index(f"1.0+{y}c"))
        return ()

    def tag_prevrange(self, tagName, index1, index2=None):
        a = self._parse(index1); lo = 0 if index2 is None else self._parse(index2)
        best = ()
        for x, y in self._tags.get(str(tagName), []):
            if lo <= x < a: best = (self.index(f"1.0+{x}c"), self.index(f"1.0+{y}c"))
        return best

    def tag_configure(self, tagName, cnf=None, **kw):
        kw = {**(cnf or {}), **kw}
        t = str(tagName)
        if not kw: return dict(self._tagconf.get(t, {}))
        self._tagconf.setdefault(t, {}).update(kw)
        if t not in self._tagorder: self._tagorder.append(t)
        mark(self)
        return None

    tag_config = tag_configure

    def tag_cget(self, tagName, option):
        return self._tagconf.get(str(tagName), {}).get(option, "")

    def tag_bind(self, tagName, sequence, func, add=None):
        t, f = str(tagName), self._tagbinds.setdefault(str(tagName), {})
        f[norm_seq(sequence)] = func
        if t not in self._tagorder: self._tagorder.append(t)
        mark(self)
        return f"tag{id(func)}"

    def tag_unbind(self, tagName, sequence, funcid=None):
        self._tagbinds.get(str(tagName), {}).pop(norm_seq(sequence), None)
        mark(self)

    def _tag_geklickt(self, tags):
        """Antippen einer Textstelle: die oberste Bindung zuerst (wie Tk bekommt jede ihren Aufruf)."""
        for folge in ("Button:1", "ButtonRelease:1"):
            for t in tags:
                func = self._tagbinds.get(t, {}).get(folge)
                if func is not None: func(Event(self, num=1))

    def tag_raise(self, tagName, aboveThis=None):
        t = str(tagName)
        if t in self._tagorder: self._tagorder.remove(t)
        self._tagorder.append(t); mark(self)

    def tag_lower(self, tagName, belowThis=None):
        t = str(tagName)
        if t in self._tagorder: self._tagorder.remove(t)
        self._tagorder.insert(0, t); mark(self)

    # ------------------------------------------------------------ Marken
    def mark_set(self, markName, index):
        self._marks[str(markName)] = self._parse(index)

    def mark_unset(self, *markNames):
        for m in markNames:
            if m not in ("insert", "current"): self._marks.pop(str(m), None)

    def mark_names(self):
        return tuple(self._marks)

    def mark_gravity(self, markName, direction=None):
        if direction is None: return self._gravity.get(str(markName), "right")
        self._gravity[str(markName)] = direction

    def mark_next(self, index): return ""
    def mark_previous(self, index): return ""

    # ------------------------------------------------------------ Bildlauf, Undo, Auswahl
    def see(self, index):
        off = self._parse(index)
        queue_msg({"op": "see", "id": self._id, "pos": off, "end": off >= len(self._s)})

    def edit_modified(self, arg=None):
        if arg is None: return getattr(self, "_modified", False)
        self._modified = bool(arg)

    def edit_reset(self): pass
    def edit_separator(self): pass
    def edit_undo(self): pass
    def edit_redo(self): pass

    def edit(self, *args):
        return None

    def window_create(self, index, cnf=None, **kw): pass
    def image_create(self, index, cnf=None, **kw): return ""

    def bbox(self, index):
        return None

    def dlineinfo(self, index):
        return None

    # ------------------------------------------------------------ Abgleich
    def _text_changed(self, notify=True):
        self._modified = True
        with RT.lock:
            RT.text_dirty.add(self._id)
        core.wake()

    def _runs(self):
        """Inhalt als Abschnitte [text, "tag1 tag2"] (gleiche Tags zusammengefasst)."""
        s = self._s; n = len(s)
        if not self._tags: return [[s, ""]] if s else []
        events = []
        for t, rng in self._tags.items():
            for a, b in rng:
                a2, b2 = max(0, min(a, n)), max(0, min(b, n))
                if b2 > a2: events.append((a2, 1, t)); events.append((b2, -1, t))
        if not events: return [[s, ""]] if s else []
        events.sort(key=lambda e: (e[0], e[1]))
        active = {}; out = []; pos = 0; i = 0
        order = {t: k for k, t in enumerate(self._tagorder)}
        while i <= len(events):
            nxt = events[i][0] if i < len(events) else n
            if nxt > pos:
                tags = " ".join(sorted((t for t, c in active.items() if c > 0), key=lambda t: order.get(t, 0)))
                if out and out[-1][1] == tags: out[-1][0] += s[pos:nxt]
                else: out.append([s[pos:nxt], tags])
                pos = nxt
            if i == len(events): break
            p, d, t = events[i]
            active[t] = active.get(t, 0) + d
            i += 1
        if pos < n: out.append([s[pos:], ""])
        return out

    def _text_full(self):
        return {"op": "text", "id": self._id, "seq": self._seq, "full": self._runs()}

    def _text_op(self):
        chg = self._chg; self._chg = None
        if chg is None or chg == "full": return self._text_full()
        app = []
        for text, tags in chg:
            tg = " ".join(tags)
            if app and app[-1][1] == tg: app[-1][0] += text
            else: app.append([text, tg])
        return {"op": "text", "id": self._id, "seq": self._seq, "app": app}

    def _client_text(self, value, seq):
        """Eingabe in der Oberfläche (ganzer Inhalt)."""
        if self._disabled(): return
        value = str(value).replace("\r\n", "\n")
        self._s = value; self._starts = None
        for t in list(self._tags): self._tags[t] = []
        for name in self._marks: self._marks[name] = min(self._marks[name], len(value))
        self._marks["insert"] = len(value)
        self._seq = max(self._seq, int(seq or 0))
        self._chg = None
        self._modified = True

    def _tag_ropts(self):
        out = []
        for t in self._tagorder:
            conf, klick = self._tagconf.get(t) or {}, any(f.startswith("Button") for f in self._tagbinds.get(t, {}))
            if not conf and not klick: continue
            c = {"klick": 1} if klick else {}
            for k, v in conf.items():
                if k == "font":
                    f = core.font_spec(v)
                    if f: c["font"] = f
                elif v not in (None, ""):
                    c[k] = jsonable(v)
            out.append([t, c])
        return out
