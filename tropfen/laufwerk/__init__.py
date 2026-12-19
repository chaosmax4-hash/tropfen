"""(3.9.7) Laufwerke verschlüsseln – wie BitLocker, auch über oder unter BitLocker.

  xts.py        AES-256-XTS für Sektoren (wie BitLocker/VeraCrypt), schnell mit numpy
  kopf.py       Aufbau auf dem Träger, Kopf mit Schlüsselplätzen, Wiederherstellungsschlüssel, virtuelle GPT
  traeger.py    Container-Datei, Partition oder ganzer Datenträger (positionelles Lesen/Schreiben)
  volume.py     Laufwerk: entsperren, virtuelle Platte, absturzsichere Umwandlung (Journal), Schlüssel
  iscsi.py      iSCSI-Ziel auf 127.0.0.1 (CHAP) – Windows bindet das Laufwerk über seinen eingebauten Initiator ein
  windows.py    Windows-Anbindung (PowerShell-Speicherbefehle, DeviceIoControl, BitLocker-Assistent, DPAPI)
  dienst.py     Verwaltung: anlegen, umwandeln, einbinden, trennen, entfernen
  selbsttest.py Selbsttest unter Windows nur mit Testdateien (tools/laufwerk_selbsttest.bat)"""
