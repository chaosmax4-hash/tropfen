"""Startet Tropfen in der fertigen Mac-App (packaging/macos/starter.c ruft diese Datei auf)."""
import os, sys
sys.frozen = "mac"                                                 # fertiges Programm: alle Pakete sind dabei, pip gibt es nicht
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tropfen.__main__ import main                                  # noqa: E402

if __name__ == "__main__":
    main()
