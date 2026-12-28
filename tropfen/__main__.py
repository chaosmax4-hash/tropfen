"""python -m tropfen  -> Oberfläche (seit 3.7 eine Ansicht; --einfach / --erweitert werden still angenommen);
   python -m tropfen <Befehl> …  -> Kommandozeile (python -m tropfen --hilfe)."""
import sys


VIEWS = {"--einfach": "einfach", "--erweitert": "erweitert"}


def main():
    from tropfen import speicherschutz
    speicherschutz.start(streng=len(sys.argv) > 1 and sys.argv[1] in ("laufwerke", "laufwerk-arbeit"))      # keine Speicherabbilder mit Schlüsseln
    # (3.9.7) Fenster „Laufwerke verschlüsseln“ (läuft mit Administratorrechten als eigener Prozess)
    if len(sys.argv) > 1 and sys.argv[1] == "laufwerke":
        from tropfen.gui.laufwerke import run as laufwerke_run
        laufwerke_run(auto="--auto" in sys.argv); return
    if len(sys.argv) in (3, 4) and sys.argv[1] == "--taste-hoeren":      # (3.9.7) Linux und Mac: Hilfsprogramm für die Taste, die überall gilt
        from tropfen.data.ueberall import main_taste
        sys.exit(main_taste(*sys.argv[2:]))
    # (3.9.7) Explorer: Rechtsklick auf ein Laufwerk („Tropfen“ → Verschlüsseln/Sperren/Verwalten), Doppelklick auf .tlw
    if len(sys.argv) > 1 and sys.argv[1].startswith("--laufwerk-"):
        from tropfen.gui.laufwerke import auftrag_geben
        sys.exit(auftrag_geben(sys.argv[1][len("--laufwerk-"):], sys.argv[2] if len(sys.argv) > 2 else ""))
    # (3.9.7) Deinstallation (MSI, nur beim echten Entfernen – nicht beim Update): alle Explorer-Einträge weg
    if len(sys.argv) > 1 and sys.argv[1] == "--explorer-entfernen":
        if sys.platform.startswith("win"):
            from tropfen.gui import winshell
            winshell.uninstall()
        else:
            from tropfen.gui import posixshell
            posixshell.uninstall_files()
        sys.exit(0)
    if len(sys.argv) > 1 and sys.argv[1] == "laufwerk-arbeit":           # Linux: kopieren und vergleichen (intern)
        from tropfen.laufwerk.arbeit import main as lw_arbeit
        sys.exit(lw_arbeit())
    if len(sys.argv) > 1 and sys.argv[1] == "laufwerk-selbsttest":
        from tropfen.laufwerk.selbsttest import main as lw_test
        sys.exit(lw_test(sys.argv[2:]))
    # (3.9) Explorer/„Senden an“/Drag & Drop aufs Programmsymbol: Pfad(e) → Oberfläche mit passender Aktion
    if len(sys.argv) > 1 and (sys.argv[1] in ("--oeffnen", "--verschluesseln") or
                              (not sys.argv[1].startswith("-") and __import__("os").path.exists(sys.argv[1]))):
        from tropfen.gui.app import run
        verb = sys.argv[1] if sys.argv[1].startswith("--") else "--oeffnen"
        paths = [p for p in sys.argv[1:] if not p.startswith("--")]
        run(None, open_paths=paths, verb=verb); return
    if len(sys.argv) > 1 and not (len(sys.argv) == 2 and sys.argv[1] in VIEWS):
        from tropfen.cli import main as cli_main
        sys.exit(cli_main(sys.argv[1:]))
    from tropfen.gui.app import run
    run(VIEWS.get(sys.argv[1]) if len(sys.argv) == 2 else None)


if __name__ == "__main__":
    main()
