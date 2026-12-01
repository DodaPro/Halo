# -*- coding: utf-8 -*-
"""
Halo — File Type Detector
=========================
Identifies a file by its CONTENT (magic bytes / container structure),
not by trusting its extension — a renamed file must never fool the
converter. Falls back to the extension when the content is inconclusive.
"""

import os
import zipfile

_SIGNATURES = [
    (b"%PDF-", ".pdf"),
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"\xff\xd8\xff", ".jpg"),
    (b"GIF8", ".gif"),
    (b"BM", ".bmp"),
    (b"II*\x00", ".tif"),
    (b"MM\x00*", ".tif"),
    (b"ID3", ".mp3"),
    (b"\xff\xfb", ".mp3"),
    (b"fLaC", ".flac"),
    (b"OggS", ".ogg"),
    (b"FLV\x01", ".flv"),
    (b"\x00\x00\x01\xba", ".mpg"),          # MPEG program stream
    (b"#!AMR", ".amr"),
    (b"{\rtf", ".rtf"),
    (b"WEBVTT", ".vtt"),
    (b"\x00\x01\x00\x00", ".ttf"),          # TrueType outlines
    (b"OTTO", ".otf"),                      # CFF outlines
    (b"wOF2", ".woff2"),
    (b"wOFF", ".woff"),
    # ASF container (WMV/WMA) GUID header
    (b"\x30\x26\xb2\x75\x8e\x66\xcf\x11\xa6\xd9\x00\xaa\x00\x62\xce\x6c",
     ".wmv"),
]

# ISO-BMFF major brands -> extension (HEIC/HEIF/AVIF/M4V/3GP family)
_FTYP_BRANDS = {
    b"heic": ".heic", b"heix": ".heic", b"hevc": ".heic",
    b"hevx": ".heic", b"heim": ".heic", b"heis": ".heic",
    b"mif1": ".heic", b"mif2": ".heic", b"msf1": ".heic",
    b"avif": ".avif", b"avis": ".avif",
    b"M4V ": ".m4v", b"M4VH": ".m4v", b"M4VP": ".m4v",
    b"3gp4": ".3gp", b"3gp5": ".3gp", b"3gp6": ".3gp",
    b"3ge6": ".3gp", b"3ge7": ".3gp", b"3gg6": ".3gp",
}


def _zip_office_kind(path):
    """DOCX/XLSX/PPTX are ZIP containers — tell them apart by content."""
    try:
        mimetype = None
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            if "mimetype" in names:
                with z.open("mimetype") as fh:
                    mimetype = fh.read(64).strip()
        if any(n.startswith("word/") for n in names):
            return ".docx"
        if any(n.startswith("xl/") for n in names):
            return ".xlsx"
        if any(n.startswith("ppt/") for n in names):
            return ".pptx"
        if any(n.startswith("content.xml") or n.endswith(".odt")
               for n in names):
            return ".odt"
        if mimetype == b"application/epub+zip":
            return ".epub"
    except (zipfile.BadZipFile, OSError):
        pass
    return None


def detect(path):
    """Return the real extension (e.g. '.pdf') for a file, or None."""
    ext = os.path.splitext(path)[1].lower()
    try:
        with open(path, "rb") as f:
            head = f.read(16)
    except OSError:
        return ext or None

    # ADTS AAC frames start FFF1/FFF9 — distinct from MP3's FFFB.
    if len(head) >= 2 and head[0] == 0xFF and head[1] in (0xF1, 0xF9):
        return ".aac"
    for sig, kind in _SIGNATURES:
        if head.startswith(sig):
            if kind == ".wmv" and ext == ".wma":
                return ".wma"       # ASF audio-only file
            if kind == ".ogg" and ext == ".opus":
                return ".opus"      # Opus lives in an Ogg container
            return kind
    if head.startswith(b"FORM") and head[8:12] == b"AIFF":
        return ".aiff"
    if head.startswith(b"RIFF"):
        form = head[8:12]
        if form == b"WEBP":
            return ".webp"
        if form == b"WAVE":
            return ".wav"
        if form == b"AVI ":
            return ".avi"
    if head[4:8] == b"ftyp":  # ISO-BMFF family: mp4/mov/m4a/heic/avif/…
        brand = head[8:12]
        if brand in _FTYP_BRANDS:
            kind = _FTYP_BRANDS[brand]
            if kind == ".heic" and ext == ".heif":
                return ".heif"
            return kind
        if brand.startswith(b"M4A"):
            return ".m4a"
        if brand in (b"qt  ",):
            return ".mov"
        return ".mp4"
    if head.startswith(b"\x1a\x45\xdf\xa3"):  # EBML: mkv / webm
        return ".mkv" if ext != ".webm" else ".webm"
    if head.startswith(b"PK\x03\x04"):
        return _zip_office_kind(path) or ext or None
    if head.lstrip().startswith(b"<svg") or b"<svg" in head:
        return ".svg"
    return ext or None
