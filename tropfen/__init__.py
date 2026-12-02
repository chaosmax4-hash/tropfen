"""Tropfen – Verschlüsselung (S1 · S2 · S3), Dateien, Schlüsselbund und Übertragung als Text, Bits oder Ton
(BFSK, OFDM-Funkmodem, Live-Audio).

Schichten (von unten nach oben, jede importiert nur nach unten):
  deps, errors, resources, version, textutil   Grundlagen: optionale Pakete, Fehler, Budgets/Abbruch/Fortschritt
  core/        Krypto-Schicht      S1, S2, S3, Schlüsselableitung, Datei-Container
  legacy/      Altformate          nur lesen: Tropfen 2.0/2.1
  audio/       Übertragungs-Schicht BFSK, OFDM, LDPC, Kanaltest, Fountain-Code, Sitzungen, Live-Audio, Auto-Rate
  data/        Daten-Schicht       Schlüsselbund, Dateitypen, Einstellungen, sicheres Schreiben
  app/         Anwendungs-Schicht  Aufträge (Encodieren/Decodieren/Dateien), ohne GUI testbar
  gui/, cli.py Oberfläche und Kommandozeile
"""
from tropfen.version import VERSION  # noqa: F401
