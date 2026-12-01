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
]


def _zip_office_kind(path):
    """DOCX/XLSX/PPTX are ZIP containers — tell them apart by content."""
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
        if any(n.startswith("word/") for n in names):
            return ".docx"
        if any(n.startswith("xl/") for n in names):
            return ".xlsx"
        if any(n.startswith("ppt/") for n in names):
            return ".pptx"
        if any(n.startswith("content.xml") or n.endswith(".odt")
               for n in names):
            return ".odt"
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

    for sig, kind in _SIGNATURES:
        if head.startswith(sig):
            return kind
    if head.startswith(b"RIFF"):
        form = head[8:12]
        if form == b"WEBP":
            return ".webp"
        if form == b"WAVE":
            return ".wav"
        if form == b"AVI ":
            return ".avi"
    if head[4:8] == b"ftyp":  # ISO-BMFF family: mp4 / mov / m4a
        brand = head[8:12]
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
