"""python -m tropfen  -> Oberfläche (seit 3.7 eine Ansicht; --einfach / --erweitert werden still angenommen);
   python -m tropfen <Befehl> …  -> Kommandozeile (python -m tropfen --hilfe)."""
import sys


VIEWS = {"--einfach": "einfach", "--erweitert": "erweitert"}


def main():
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
