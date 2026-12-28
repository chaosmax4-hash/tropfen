#!/usr/bin/env python3
"""Tropfen-Sync-Server starten:  python tools/sync_server.py --token GEHEIM   (alles Weitere: tropfen/data/syncserver.py)"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tropfen.data.syncserver import main  # noqa: E402

if __name__ == "__main__":
    main()
