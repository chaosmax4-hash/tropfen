"""python -m tropfen  -> Oberfläche (seit 3.7 eine Ansicht; --einfach / --erweitert werden still angenommen);
   python -m tropfen <Befehl> …  -> Kommandozeile (python -m tropfen --hilfe)."""
import sys


VIEWS = {"--einfach": "einfach", "--erweitert": "erweitert"}


def main():
    if len(sys.argv) > 1 and not (len(sys.argv) == 2 and sys.argv[1] in VIEWS):
        from tropfen.cli import main as cli_main
        sys.exit(cli_main(sys.argv[1:]))
    from tropfen.gui.app import run
    run(VIEWS.get(sys.argv[1]) if len(sys.argv) == 2 else None)


if __name__ == "__main__":
    main()
