"""Test-Hilfen: Tropfen über tkweb starten und im (Handy-)Browser bedienen."""
import os, subprocess, sys, time
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
S = os.environ.get("TKWEB_OUT", os.path.join(HERE, "_out"))
SRC = os.environ.get("TROPFEN_SRC", os.path.abspath(os.path.join(HERE, "..", "..")))

class UI:
    def __init__(self, port, view="-", home=None, cfg=None, w=412, h=915, dpr=1, src=SRC, alt=False):
        self.port = port
        os.makedirs(os.path.join(S, "shots"), exist_ok=True)
        home = home or os.path.join(S, "home"); os.makedirs(home, exist_ok=True)
        env = dict(os.environ, TROPFEN_CONFIG=cfg or os.path.join(S, f"cfg_{port}.json"))
        self.log = os.path.join(S, f"dev_{port}.log")
        self.proc = subprocess.Popen([sys.executable, "-u", os.path.join(HERE, "run_dev.py"), src, str(port), view, home],
                                     stdout=open(self.log, "w"), stderr=subprocess.STDOUT, env=env)
        for _ in range(100):
            time.sleep(0.1)
            if "tkweb:" in open(self.log).read(): break
        self.pw = sync_playwright().start()
        self.b = self.pw.chromium.launch()
        self.ctx = self.b.new_context(viewport={"width": w, "height": h}, device_scale_factor=dpr, is_mobile=True, has_touch=True)
        self.pg = self.ctx.new_page()
        if alt: self.alt_webview()
        self.errs = []
        self.pg.on("console", lambda m: self.errs.append(f"{m.type}: {m.text}") if m.type in ("error",) else None)
        self.pg.on("pageerror", lambda e: self.errs.append(f"pageerror: {e}"))
        self.pg.on("dialog", lambda d: d.accept(self.prompt_answer) if d.type == "prompt" else d.accept())
        self.prompt_answer = "Neu"
        self.pg.goto(f"http://127.0.0.1:{port}/")
        self.pg.wait_for_timeout(1200)

    def alt_webview(self):
        """Wie eine „Android System WebView“ von 2020 (83, Android 11 ohne Updates): kein replaceChildren, kein „gap“ in Zeilen, kein „inset“"""
        def ohne(route, *weg):
            a = route.fetch(); t = a.text()
            for w in weg: t = t.replace(w, "--weg-" + w)
            route.fulfill(response=a, body=t)
        self.ctx.route("**/tk.css", lambda x: ohne(x, "gap:", "inset:"))
        self.ctx.route("**/tk.js", lambda x: ohne(x, "row-gap:"))
        self.ctx.add_init_script("delete Element.prototype.replaceChildren; delete String.prototype.replaceAll; delete Array.prototype.at;")

    def wait(self, ms=400): self.pg.wait_for_timeout(ms)
    def top(self): return self.pg.locator(".tkwin:not(.hidden)").last
    def shot(self, name, full=False):
        self.pg.screenshot(path=os.path.join(S, "shots", name + ".png"))
    def scroller(self):
        return self.pg.evaluate_handle("""() => { const w=[...document.querySelectorAll('.tkwin:not(.hidden)')].pop();
           const c=[...w.querySelectorAll('.tk-scrollarea, .tkbody')].find(e=>e.scrollHeight>e.clientHeight+4); return c||w.querySelector('.tkbody'); }""")
    def scroll_shots(self, name, maxn=12):
        h = self.scroller(); i = 0
        self.pg.evaluate("e => e.scrollTop = 0", h); self.wait(150)
        while i < maxn:
            self.shot(f"{name}_{i}")
            top = self.pg.evaluate("e => e.scrollTop", h)
            self.pg.evaluate("e => e.scrollTop += e.clientHeight * 0.85", h); self.wait(150)
            if self.pg.evaluate("e => e.scrollTop", h) == top: break
            i += 1
        return i + 1
    def btn(self, text, exact=True):
        return self.pg.locator(".tkwin:not(.hidden) button.tkbtn", has_text=text).filter(visible=True) if not exact else \
               self.pg.locator(".tkwin:not(.hidden) button.tkbtn").filter(has_text=text).filter(visible=True)
    def click(self, text, nth=0):
        loc = self.pg.get_by_role("button", name=text, exact=True).filter(visible=True)
        loc.nth(nth).click(); self.wait()
    def seite(self, name):
        """Reiter oben wählen (Nachricht · Dateien · Laufwerke · Schlüssel · Ton · Einstellungen · Hilfe)"""
        self.pg.locator(".tkwin:not(.hidden) .k-Reiter .tkbtn").filter(has_text=name).first.click(); self.wait()
    def dlg_text(self):
        return self.pg.locator("#overlay .tkdlg").last.inner_text()
    def dlg_click(self, text):
        self.pg.locator("#overlay .tkdlg button", has_text=text).last.click(); self.wait()
    def close(self):
        try: self.b.close(); self.pw.stop()
        except Exception: pass
        self.proc.terminate()
        try: self.proc.wait(5)
        except Exception: self.proc.kill()
    def devlog(self): return open(self.log).read()
