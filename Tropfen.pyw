# -*- coding: utf-8 -*-
"""Tropfen – Starter. Doppelklick startet die Oberfläche; das Paket „tropfen“ liegt im selben Ordner.
   Kommandozeile:  python Tropfen.pyw --hilfe   (oder nach „pip install .“:  tropfen --hilfe)"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from tropfen.__main__ import main  # noqa: E402

if __name__ == "__main__":
    main()
