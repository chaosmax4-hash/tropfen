"""3.9.2: Plugin, Web-App und Browser-Erweiterung zeigen dieselbe Hilfe wie die App – discord/src/hilfe_text.js muss zur
   Hilfe der App (help.py, help_en.py) passen. Aufruf: python3 test_hilfe_js.py"""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
r = subprocess.run([sys.executable, os.path.join(HERE, "..", "tools", "hilfe_js.py"), "--pruefen"], capture_output=True, text=True)
print(r.stdout.strip() or r.stderr.strip())
print("ALLES OK" if r.returncode == 0 else "1 FEHLER – python3 tools/hilfe_js.py ausführen")
sys.exit(r.returncode)
