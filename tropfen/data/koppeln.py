"""Geräte koppeln (3.9.7): Ein QR-Code bringt ein weiteres Gerät in den Geräte-Sync – ohne dort Ablageort, Token und Sync-Passwort
   einzutippen. Er benutzt denselben Umschlag wie der Einmal-QR (qrbund.py): mit einem Code geschützt (zuerst S1, dann S2), nur kurz
   gültig, jedes Gerät nimmt ihn nur einmal an. Der Inhalt ist kein Schlüsselbund, sondern:

     {"format": "tropfen-koppeln", "v": 1, "ziele": {"art": "gist" | "repo" | "server" | "ordner", …}, "pw": Sync-Passwort, "auto": true}

   Ein Ordner liegt auf jedem Gerät woanders: sein Pfad wird nicht mitgeschickt, das neue Gerät fragt danach. Dasselbe Format haben
   Discord-Plugin, Web-App und Erweiterung (discord/src/koppeln.js)."""
FORMAT, VERSION = "tropfen-koppeln", 1
TOKEN_SEITE = "https://github.com/settings/tokens"         # hier erneuert man den GitHub-Token
TOKEN_HINWEIS = ("Im QR-Code steckt auch dein GitHub-Token. Hat jemand Fremdes QR-Code und Code gesehen, erneuere den Token auf GitHub und trage "
                 "den neuen auf deinen Geräten ein.")
FELDER = {"gist": ("token", "gist_id"), "repo": ("token", "repo"), "server": ("url", "token"), "ordner": ()}
NAMEN = {"gist": "Privater GitHub-Gist", "repo": "Privates GitHub-Repository", "server": "Eigener Sync-Server",
         "ordner": "Ordner (OneDrive, Dropbox, Google Drive, USB …)"}
PFLICHT = {"gist": ("token", "gist_id"), "repo": ("token", "repo"), "server": ("url",), "ordner": ()}


class KoppelnFehler(ValueError):
    pass


def ist_paket(obj) -> bool:
    return isinstance(obj, dict) and obj.get("format") == FORMAT


def paket(ziele: dict, pw: str, auto: bool = True) -> dict:
    """Inhalt des QR-Codes aus den Sync-Einstellungen dieses Geräts."""
    art = (ziele or {}).get("art")
    if art == "dokument": art = "ordner"                   # die Datei in der Cloud-App liegt für andere Geräte in einem Ordner
    if art not in FELDER: raise KoppelnFehler("Erst den Geräte-Sync hier einrichten: Ablageort wählen und einmal abgleichen.")
    if not pw: raise KoppelnFehler("Bitte erst das Sync-Passwort eingeben.")
    if any(not str(ziele.get(k) or "").strip() for k in PFLICHT[art]):
        raise KoppelnFehler("Erst einmal „Jetzt abgleichen“ – danach stehen alle Angaben fest, die das andere Gerät braucht.")
    return {"format": FORMAT, "v": VERSION, "ziele": {"art": art, **{k: str(ziele.get(k) or "").strip() for k in FELDER[art]}},
            "pw": pw, "auto": bool(auto)}


def lesen(obj) -> dict:
    """Empfangenes Paket prüfen: {"ziele", "pw", "auto"} – nur bekannte Felder, begrenzte Länge."""
    z = obj.get("ziele") if ist_paket(obj) else None
    if obj.get("v") != VERSION: raise KoppelnFehler("Dieser QR kommt von einer neueren Tropfen-Version – bitte Tropfen aktualisieren.")
    if not isinstance(z, dict) or z.get("art") not in FELDER or not isinstance(obj.get("pw"), str) or not obj["pw"] or len(obj["pw"]) > 1000:
        raise KoppelnFehler("Der QR zum Koppeln ist beschädigt.")
    art, ziele = z["art"], {"art": z["art"]}
    for k in FELDER[art]:
        v = z.get(k, "")
        if not isinstance(v, str) or len(v) > 2000: raise KoppelnFehler("Der QR zum Koppeln ist beschädigt.")
        ziele[k] = v.strip()
    if any(not ziele[k] for k in PFLICHT[art]): raise KoppelnFehler("Der QR zum Koppeln ist beschädigt.")
    return {"ziele": ziele, "pw": obj["pw"], "auto": bool(obj.get("auto", True))}
