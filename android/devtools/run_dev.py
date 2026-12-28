"""Tropfen-Oberfläche über tkweb im Browser starten (Entwicklung/Tests am PC).
   python3 run_dev.py <tropfen-quelle> <port> [-] [testordner]"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(HERE, "..", "app", "src", "main", "python")
WEB = os.path.join(HERE, "..", "app", "src", "main", "assets", "web")
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..")
port = int(sys.argv[2]) if len(sys.argv) > 2 else 8765
view = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "-" else None
home = sys.argv[4] if len(sys.argv) > 4 else None
sys.path[:0] = [os.path.abspath(PY), os.path.abspath(src)]
stubs = os.path.join(os.path.abspath(src), "tests", "stubs_nacl")
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    if os.path.isdir(stubs): sys.path.append(stubs)
from tkweb import devserver
from tkweb.core import RT
from tkweb.platform import DesktopPlatform
RT.platform = DesktopPlatform(home=home)
srv, tr = devserver.serve(os.path.abspath(WEB), port)
print(f"tkweb: http://127.0.0.1:{srv.server_address[1]}/", flush=True)
from tropfen.data import sync
sync.DokumentTarget.zugriff = RT.platform
from tropfen.gui import app as A
A.run(view)
print("tkweb: Oberfläche beendet", flush=True)
