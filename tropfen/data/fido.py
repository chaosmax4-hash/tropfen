"""Daten-Schicht (3.9.7): Sicherheitsschlüssel und Windows Hello als Schloss für die gespeicherten Schlüsselbunde (tresor.py).

   Ein FIDO2-Schlüssel (YubiKey, Nitrokey, SoloKey, Token2 …) kann mit der Erweiterung „hmac-secret“ (im Browser „prf“) aus einem festen Wert einen
   geheimen machen: HMAC(Geheimnis im Chip, Wert). Heraus kommt nur dieses Ergebnis, nie das Geheimnis, und nur nach PIN oder Fingerabdruck und einer
   Berührung. Tropfen verpackt damit den Tresor-Schlüssel. Ohne genau diesen Schlüssel geht das Schloss nicht auf, auch nicht durch Probieren.

   Windows: über webauthn.dll – das Fenster dafür kommt von Windows. Es nimmt Schlüssel an USB und NFC, und Windows Hello (Gesicht, Finger, PIN), wenn der
   PC das dafür kann (neuere Windows-11-Fassungen). Linux und macOS: Schlüssel am USB-Anschluss; die PIN fragt Tropfen selbst.
   Gebraucht wird das Paket „fido2“ (Yubico, BSD-Lizenz); in den fertigen Paketen ist es dabei. Auf Android macht das der Fingerabdruck (tresor.py)."""
import hashlib, os, sys, threading

RP, NAME = "chaosmax4-hash.github.io", "Tropfen"           # dieselbe Kennung wie die Web-App
ZEIT = 120_000                                             # Millisekunden für eine Berührung


class FidoFehler(ValueError):
    pass


def _windows() -> bool: return sys.platform.startswith("win")


def geht() -> str:
    """Was es hier gibt: "windows" (Windows Hello und Sicherheitsschlüssel), "usb" (Sicherheitsschlüssel) oder "" (nichts)"""
    if sys.platform == "android" or os.environ.get("ANDROID_ROOT"): return ""
    try:
        if _windows():
            from fido2.client.windows import WindowsClient
            return "windows" if WindowsClient.is_available() else ""
        from fido2.client import Fido2Client  # noqa: F401
        from fido2.hid import CtapHidDevice  # noqa: F401
    except Exception: return ""                             # Paket fehlt, Python zu alt oder System ohne webauthn.dll
    return "usb"


def bibliothek() -> str:
    """"" = das Paket „fido2“ ist vollständig da, sonst der Grund (für den Selbsttest der fertigen Programme)"""
    try:
        import fido2.client  # noqa: F401
        from fido2.rpid import verify_rp_id
        return "" if verify_rp_id(RP, "https://" + RP) else "fido2 rechnet falsch"          # braucht auch die Liste der Domain-Endungen
    except Exception as e: return f"fido2 fehlt ({e})"


def wert(tresor_id: str) -> bytes:
    """Der feste Wert, aus dem der Schlüssel das Geheimnis dieses Tresors rechnet (nicht geheim)"""
    return hashlib.sha256(b"Tropfen/Tresor/Sicherheitsschluessel|" + tresor_id.encode()).digest()


class Rueckfrage:
    """Was unterwegs vom Menschen gebraucht wird. Die Oberfläche überschreibt beides; aufgerufen wird es aus einem Hintergrund-Faden."""

    def pin(self) -> str: return ""                         # leer = abbrechen
    def beruehren(self): pass


def _klienten(frage: Rueckfrage, kennungen=()) -> list:
    """Womit Tropfen reden kann. kennungen: Stecken mehrere Schlüssel, nur die, auf denen eine davon liegt (sonst fragte Tropfen nach der falschen PIN)."""
    from fido2.client import DefaultClientDataCollector
    sammler = DefaultClientDataCollector("https://" + RP)
    if _windows():
        from fido2.client.windows import WindowsClient
        return [WindowsClient(sammler)]
    from fido2.client import Fido2Client, UserInteraction
    from fido2.ctap2.extensions import HmacSecretExtension

    class Fragen(UserInteraction):
        def prompt_up(self): frage.beruehren()
        def request_pin(self, permissions, rp_id): return frage.pin() or None
        def request_uv(self, permissions, rp_id): frage.beruehren(); return True
    geraete = _geraete()
    if not geraete: raise FidoFehler("Kein Sicherheitsschlüssel gefunden. Bitte einstecken und nochmal versuchen.")
    if len(geraete) > 1 and kennungen: geraete = [g for g in geraete if _liegt_darauf(g, kennungen)]
    return [Fido2Client(g, sammler, user_interaction=Fragen(), extensions=[HmacSecretExtension()]) for g in geraete]


def _liegt_darauf(geraet, kennungen) -> bool:
    """Ohne Berührung und ohne PIN nachsehen"""
    from fido2.ctap import CtapError
    from fido2.ctap2 import Ctap2
    try: Ctap2(geraet).get_assertion(RP, bytes(32), [{"type": "public-key", "id": k} for k in kennungen], options={"up": False})
    except CtapError as ex: return ex.code != CtapError.ERR.NO_CREDENTIALS
    except Exception: return True
    return True


def _geraete() -> list:
    from fido2.hid import CtapHidDevice
    try: return list(CtapHidDevice.list_devices())
    except PermissionError: raise FidoFehler("Linux lässt Tropfen nicht an den Sicherheitsschlüssel (es fehlt die udev-Regel, Paket „libfido2“ oder „libu2f-udev“).") from None


def _deutsch(ex) -> FidoFehler:
    """Fehler der Bibliothek → ein Satz, mit dem man etwas anfangen kann"""
    grund, code = getattr(ex, "cause", None), getattr(getattr(ex, "code", None), "name", "")
    art = getattr(getattr(grund, "code", None), "name", "") or str(grund or "")
    if "PIN_INVALID" in art or "PIN_AUTH_INVALID" in art: return FidoFehler("Die PIN stimmt nicht.")
    if "PIN_AUTH_BLOCKED" in art: return FidoFehler("Zu oft falsch: Bitte den Sicherheitsschlüssel abziehen, wieder einstecken und nochmal versuchen.")
    if "PIN_BLOCKED" in art: return FidoFehler("Der Sicherheitsschlüssel ist gesperrt, weil die PIN zu oft falsch war.")
    if "PIN required" in art: return FidoFehler("Abgebrochen.")
    if code == "CONFIGURATION_UNSUPPORTED": return FidoFehler("Dieser Sicherheitsschlüssel hat noch keine PIN. Bitte zuerst eine festlegen (Chrome: Einstellungen → Datenschutz und Sicherheit → "
                                                             "Sicherheit → Sicherheitsschlüssel verwalten), dann nochmal.")
    if "CREDENTIAL_EXCLUDED" in art or code == "DEVICE_INELIGIBLE" and "NO_CREDENTIALS" not in art: return FidoFehler("Dieser Sicherheitsschlüssel ist schon eingerichtet.")
    if "NO_CREDENTIALS" in art: return FidoFehler("Dieser Sicherheitsschlüssel gehört nicht zu diesen Schlüsselbunden.")
    if code == "TIMEOUT": return FidoFehler("Zu lange gewartet oder abgebrochen.")
    if isinstance(grund, OSError):                          # Windows: abgebrochen, abgelehnt, nicht unterstützt …
        nr = (getattr(grund, "winerror", 0) or 0) & 0xFFFFFFFF
        return FidoFehler("Abgebrochen." if nr in (0x800704C7, 0x80090036) else "Zu lange gewartet oder abgebrochen." if nr == 0x800705B4 else
                          "Dieser Sicherheitsschlüssel ist schon eingerichtet." if nr == 0x8009000F else f"Windows meldet einen Fehler: {grund.strerror or grund}")
    return FidoFehler(f"Der Sicherheitsschlüssel meldet einen Fehler: {grund or ex}")


def anlegen(tresor_id: str, vorhandene=(), frage: Rueckfrage = None, halt: threading.Event = None) -> tuple:
    """Einen Schlüssel für diesen Tresor einrichten → (Kennung, Geheimnis 32 Byte). Zwei Berührungen: einrichten und gleich die Probe, so wie später."""
    from fido2.client import ClientError
    from fido2.webauthn import (AuthenticatorSelectionCriteria, PublicKeyCredentialCreationOptions, PublicKeyCredentialDescriptor, PublicKeyCredentialParameters,
                                PublicKeyCredentialRpEntity, PublicKeyCredentialUserEntity, UserVerificationRequirement)
    ks = _klienten(frage or Rueckfrage())
    if len(ks) > 1: raise FidoFehler("Es stecken mehrere Sicherheitsschlüssel. Bitte nur den einstecken, der eingerichtet werden soll.")
    opt = PublicKeyCredentialCreationOptions(
        rp=PublicKeyCredentialRpEntity(id=RP, name=NAME), user=PublicKeyCredentialUserEntity(id=os.urandom(16), name="Tropfen", display_name="Tropfen"), challenge=os.urandom(32),
        pub_key_cred_params=[PublicKeyCredentialParameters(type="public-key", alg=a) for a in (-7, -8, -257)], timeout=ZEIT,
        exclude_credentials=[PublicKeyCredentialDescriptor(type="public-key", id=k) for k in vorhandene] or None,
        authenticator_selection=AuthenticatorSelectionCriteria(user_verification=UserVerificationRequirement.REQUIRED), extensions={"prf": {}})
    try: r = ks[0].make_credential(opt, event=halt)
    except ClientError as ex: raise _deutsch(ex) from None
    if not getattr(getattr(r.client_extension_results, "prf", None), "enabled", False):
        raise FidoFehler("Das kann dieser Schlüssel leider nicht (ihm fehlt „hmac-secret“). Bei Windows Hello braucht es dafür ein neueres Windows 11.")
    k, geheim = rechnen(tresor_id, [r.raw_id], frage, halt)
    return k, geheim


def rechnen(tresor_id: str, kennungen, frage: Rueckfrage = None, halt: threading.Event = None) -> tuple:
    """Mit einem der eingerichteten Schlüssel → (seine Kennung, Geheimnis 32 Byte)"""
    from fido2.client import ClientError
    from fido2.webauthn import PublicKeyCredentialDescriptor, PublicKeyCredentialRequestOptions, UserVerificationRequirement
    fehler = None
    for k in _klienten(frage or Rueckfrage(), kennungen):
        opt = PublicKeyCredentialRequestOptions(challenge=os.urandom(32), timeout=ZEIT, rp_id=RP, user_verification=UserVerificationRequirement.REQUIRED,
                                                allow_credentials=[PublicKeyCredentialDescriptor(type="public-key", id=x) for x in kennungen],
                                                extensions={"prf": {"eval": {"first": wert(tresor_id)}}})
        try: r = k.get_assertion(opt, event=halt).get_response(0)
        except ClientError as ex:
            fehler = _deutsch(ex)
            if ex.code != ClientError.ERR.DEVICE_INELIGIBLE: raise fehler from None
            fehler = FidoFehler("Dieser Sicherheitsschlüssel gehört nicht zu diesen Schlüsselbunden."); continue
        geheim = getattr(getattr(getattr(r.client_extension_results, "prf", None), "results", None), "first", None)
        if not isinstance(geheim, bytes) or len(geheim) != 32:
            raise FidoFehler("Das kann dieser Schlüssel leider nicht (ihm fehlt „hmac-secret“). Bei Windows Hello braucht es dafür ein neueres Windows 11.")
        return bytes(r.raw_id), geheim
    raise fehler or FidoFehler("Dieser Sicherheitsschlüssel gehört nicht zu diesen Schlüsselbunden.")
