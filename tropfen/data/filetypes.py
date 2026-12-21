"""Daten-Schicht: Dateityp erkennen (an den ersten Bytes, nicht am Namen) – für Anzeige und die Entscheidung, ob
   Kompression vor dem Verschlüsseln lohnt. Video (Matroska/MKV/WebM, MP4/MOV, AVI) mit Codec-Erkennung
   (AV1, VP9, VP8, H.264/AVC, H.265/HEVC), Bilder, Audio, Dokumente, Archive."""
import os

_MKV_CODECS = [(b"V_AV1", "AV1"), (b"V_VP9", "VP9"), (b"V_VP8", "VP8"), (b"V_MPEGH/ISO/HEVC", "H.265/HEVC"),
               (b"V_MPEG4/ISO/AVC", "H.264/AVC"), (b"V_MPEG2", "MPEG-2"), (b"V_THEORA", "Theora")]
_MKV_AUDIO = [(b"A_OPUS", "Opus"), (b"A_AAC", "AAC"), (b"A_FLAC", "FLAC"), (b"A_VORBIS", "Vorbis"), (b"A_AC3", "AC-3"),
              (b"A_EAC3", "E-AC-3"), (b"A_DTS", "DTS"), (b"A_MPEG/L3", "MP3"), (b"A_PCM", "PCM")]
_MP4_CODECS = [(b"av01", "AV1"), (b"vp09", "VP9"), (b"hvc1", "H.265/HEVC"), (b"hev1", "H.265/HEVC"),
               (b"avc1", "H.264/AVC"), (b"avc3", "H.264/AVC")]


def _scan(path: str, n: int) -> bytes:
    with open(path, "rb") as f:
        return f.read(n)


def _codecs(blob: bytes, table) -> list:
    out = []
    for sig, name in table:
        if sig in blob and name not in out: out.append(name)
    return out


def detect_bytes(head: bytes, name: str = "", deep: bytes = b"") -> dict:
    """head: erste Bytes (≥ 64 KiB empfohlen); deep: optional mehr Bytes für die Codec-Suche bei Videos."""
    blob = deep or head
    def r(desc, compressible, kind): return {"desc": desc, "compressible": compressible, "kind": kind}
    if head[:4] == b"TRPF": return r("Tropfen-Datei (bereits verschlüsselt)", False, "tropfen")
    if head[:4] == b"\x1a\x45\xdf\xa3":
        webm = b"webm" in head[:64]
        v = _codecs(blob, _MKV_CODECS); a = _codecs(blob, _MKV_AUDIO)
        desc = ("Video: WebM" if webm else "Video: Matroska (MKV)") + (f", Codec {'/'.join(v)}" if v else "") + \
               (f", Ton {'/'.join(a)}" if a else "")
        return r(desc, False, "video")
    if head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand in (b"avif", b"avis"): return r("Bild: AVIF (AV1)", False, "image")
        if brand in (b"heic", b"heix", b"mif1", b"msf1", b"hevc"): return r("Bild: HEIF/HEIC", False, "image")
        v = _codecs(blob, _MP4_CODECS)
        kind = "QuickTime (MOV)" if brand == b"qt  " else ("Audio: M4A" if brand in (b"M4A ", b"M4B ") else "MP4")
        if kind.startswith("Audio"): return r(kind, False, "audio")
        return r(f"Video: {kind}" + (f", Codec {'/'.join(v)}" if v else ""), False, "video")
    if head[:4] == b"RIFF" and head[8:12] == b"AVI ": return r("Video: AVI", False, "video")
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE": return r("Audio: WAV", True, "audio")
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP": return r("Bild: WebP", False, "image")
    if head[:3] == b"\xff\xd8\xff": return r("Bild: JPEG", False, "image")
    if head[:8] == b"\x89PNG\r\n\x1a\n": return r("Bild: PNG", False, "image")
    if head[:4] in (b"GIF8",): return r("Bild: GIF", False, "image")
    if head[:2] == b"BM": return r("Bild: BMP", True, "image")
    if head[:4] in (b"II*\x00", b"MM\x00*"): return r("Bild: TIFF", True, "image")
    if head[:4] == b"%PDF": return r("Dokument: PDF", False, "document")
    if head[:4] == b"PK\x03\x04":
        if b"word/" in head: return r("Dokument: Word (DOCX)", False, "document")
        if b"xl/" in head: return r("Dokument: Excel (XLSX)", False, "document")
        if b"ppt/" in head: return r("Dokument: PowerPoint (PPTX)", False, "document")
        if b"mimetypeapplication/vnd.oasis" in head: return r("Dokument: OpenDocument", False, "document")
        return r("Archiv: ZIP", False, "archive")
    if head[:6] == b"7z\xbc\xaf\x27\x1c": return r("Archiv: 7-Zip", False, "archive")
    if head[:4] == b"Rar!": return r("Archiv: RAR", False, "archive")
    if head[:2] == b"\x1f\x8b": return r("Archiv: GZIP", False, "archive")
    if head[:6] == b"\xfd7zXZ\x00": return r("Archiv: XZ", False, "archive")
    if head[:4] == b"\x28\xb5\x2f\xfd": return r("Archiv: Zstandard", False, "archive")
    if head[:3] == b"BZh": return r("Archiv: BZIP2", False, "archive")
    if head[:4] == b"fLaC": return r("Audio: FLAC", False, "audio")
    if head[:4] == b"OggS":
        if b"OpusHead" in head: return r("Audio: Ogg Opus", False, "audio")
        if b"theora" in head: return r("Video: Ogg Theora", False, "video")
        return r("Audio: Ogg Vorbis", False, "audio")
    if head[:3] == b"ID3" or head[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"): return r("Audio: MP3", False, "audio")
    if head[:2] == b"MZ": return r("Programm: Windows (EXE/DLL)", True, "binary")
    if head[:4] == b"\x7fELF": return r("Programm: Linux (ELF)", True, "binary")
    if head[:5] == b"<?xml" or head[:15].lower().startswith(b"<!doctype html"): return r("Text: XML/HTML", True, "text")
    for cut in range(4):                                       # ein am Ende angeschnittenes UTF-8-Zeichen ist erlaubt
        try:
            t = head[:len(head) - cut].decode("utf-8")
        except UnicodeDecodeError:
            continue
        if t and sum(ch.isprintable() or ch in "\r\n\t" for ch in t[:4000]) > 0.97 * min(len(t), 4000):
            return r("Text (UTF-8)", True, "text")
        break
    ext = os.path.splitext(name)[1].lower()
    return r(f"Binärdaten{(' (' + ext + ')') if ext else ''}", True, "binary")


def detect_file(path: str) -> dict:
    head = _scan(path, 64 << 10)
    deep = b""
    if head[:4] == b"\x1a\x45\xdf\xa3" or head[4:8] == b"ftyp":
        deep = _scan(path, 8 << 20)                         # Spur-Infos stehen meist in den ersten MiB
    out = detect_bytes(head, os.path.basename(path), deep)
    out["size"] = os.path.getsize(path)
    return out


def human_size(n: int) -> str:
    """Größe für die Anzeige (Dezimalzeichen und „Byte“ in der Sprache der Oberfläche)."""
    from tropfen.i18n import t, zahl
    for unit, div in (("GiB", 1 << 30), ("MiB", 1 << 20), ("KiB", 1 << 10)):
        if n >= div: return f"{zahl(n / div)} {unit}"
    return t(f"{n} Byte")


def typ_text(desc: str) -> str:
    """Typ-Beschreibung aus detect_bytes (bleibt deutsch, auch in Metadaten, die zur Gegenstelle gehen) in der Sprache
       der Oberfläche: „Bild: PNG“ → „Image: PNG“, „Video: Matroska (MKV), Codec AV1, Ton Opus“ → „…, codec AV1, audio Opus“."""
    from tropfen.i18n import t
    return t(desc) if isinstance(desc, str) else desc
