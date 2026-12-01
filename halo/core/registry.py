# -*- coding: utf-8 -*-
"""
Halo — Format Registry
======================
The single source of truth for conversions: every input format maps to
its category and the list of target formats it can become, each target
naming the engine responsible for it.

Adding a conversion = adding a line here (plus the engine method when a
whole new engine is needed). The UI (main window AND the radial widget)
builds its format lists from this table and from nothing else, so the
two can never disagree.

Engine keys:
    image   Pillow-based raster conversions (+ save-as-PDF)
    trace   raster -> SVG vector (vtracer for colour, potrace for line art)
    ffmpeg  video / audio re-encoding
    pdf     PyMuPDF / pdf2docx / pdfplumber / python-pptx document work
    ocr     Tesseract OCR -> text
    office  MS Office (COM) or LibreOffice (soffice), detection-based
    text    built-in plain-text work (PyMuPDF / python-docx)
    sheets  built-in spreadsheet work (openpyxl / odfpy) — the
            no-Office fallback for spreadsheet routes
"""

# target: (target_extension, engine_key)
REGISTRY = {
    # ---------------- PDF ----------------
    ".pdf": {
        "category": "pdf",
        "targets": [
            (".docx", "pdf"),      # pdf2docx — editable Word
            (".xlsx", "pdf"),      # pdfplumber table extraction -> openpyxl
            (".pptx", "pdf"),      # python-pptx — editable slides
            (".txt",  "pdf"),      # PyMuPDF text extraction
            (".png",  "pdf"),      # PyMuPDF page rendering
            (".jpg",  "pdf"),      # PyMuPDF page rendering
        ],
    },
    # ---------------- Images ----------------
    ".png": {
        "category": "image",
        "targets": [
            (".jpg", "image"), (".webp", "image"), (".bmp", "image"),
            (".tif", "image"), (".ico", "image"), (".pdf", "image"),
            (".svg", "trace"), (".txt", "ocr"),
        ],
    },
    ".jpg": {
        "category": "image",
        "targets": [
            (".png", "image"), (".webp", "image"), (".bmp", "image"),
            (".tif", "image"), (".ico", "image"), (".pdf", "image"),
            (".svg", "trace"), (".txt", "ocr"),
        ],
    },
    ".jpeg": {
        "category": "image",
        "targets": [
            (".png", "image"), (".webp", "image"), (".bmp", "image"),
            (".pdf", "image"), (".svg", "trace"), (".txt", "ocr"),
        ],
    },
    ".webp": {
        "category": "image",
        "targets": [
            (".png", "image"), (".jpg", "image"), (".bmp", "image"),
            (".pdf", "image"), (".svg", "trace"),
        ],
    },
    ".bmp": {
        "category": "image",
        "targets": [
            (".png", "image"), (".jpg", "image"), (".webp", "image"),
            (".pdf", "image"), (".svg", "trace"),
        ],
    },
    ".tif": {
        "category": "image",
        "targets": [
            (".png", "image"), (".jpg", "image"), (".pdf", "image"),
        ],
    },
    ".tiff": {
        "category": "image",
        "targets": [
            (".png", "image"), (".jpg", "image"), (".pdf", "image"),
        ],
    },
    ".svg": {
        "category": "image",
        "targets": [
            (".png", "image"), (".jpg", "image"), (".pdf", "image"),
        ],
    },
    # ---------------- Video ----------------
    ".mp4": {
        "category": "video",
        "targets": [
            (".mkv", "ffmpeg"), (".webm", "ffmpeg"), (".mov", "ffmpeg"),
            (".avi", "ffmpeg"), (".gif", "ffmpeg"),
            (".mp3", "ffmpeg"), (".wav", "ffmpeg"),   # audio extraction
        ],
    },
    ".mkv": {
        "category": "video",
        "targets": [
            (".mp4", "ffmpeg"), (".webm", "ffmpeg"), (".mov", "ffmpeg"),
            (".gif", "ffmpeg"), (".mp3", "ffmpeg"), (".wav", "ffmpeg"),
        ],
    },
    ".webm": {
        "category": "video",
        "targets": [
            (".mp4", "ffmpeg"), (".mkv", "ffmpeg"), (".gif", "ffmpeg"),
            (".mp3", "ffmpeg"),
        ],
    },
    ".mov": {
        "category": "video",
        "targets": [
            (".mp4", "ffmpeg"), (".mkv", "ffmpeg"), (".webm", "ffmpeg"),
            (".gif", "ffmpeg"), (".mp3", "ffmpeg"),
        ],
    },
    ".avi": {
        "category": "video",
        "targets": [
            (".mp4", "ffmpeg"), (".mkv", "ffmpeg"), (".gif", "ffmpeg"),
            (".mp3", "ffmpeg"),
        ],
    },
    # ---------------- Audio ----------------
    ".mp3": {
        "category": "audio",
        "targets": [
            (".wav", "ffmpeg"), (".flac", "ffmpeg"),
            (".ogg", "ffmpeg"), (".m4a", "ffmpeg"),
        ],
    },
    ".wav": {
        "category": "audio",
        "targets": [
            (".mp3", "ffmpeg"), (".flac", "ffmpeg"),
            (".ogg", "ffmpeg"), (".m4a", "ffmpeg"),
        ],
    },
    ".flac": {
        "category": "audio",
        "targets": [
            (".mp3", "ffmpeg"), (".wav", "ffmpeg"),
            (".ogg", "ffmpeg"), (".m4a", "ffmpeg"),
        ],
    },
    ".ogg": {
        "category": "audio",
        "targets": [
            (".mp3", "ffmpeg"), (".wav", "ffmpeg"), (".flac", "ffmpeg"),
        ],
    },
    ".m4a": {
        "category": "audio",
        "targets": [
            (".mp3", "ffmpeg"), (".wav", "ffmpeg"), (".flac", "ffmpeg"),
        ],
    },
    # ---------------- Office documents ----------------
    ".docx": {
        "category": "office",
        "targets": [
            (".pdf", "office"), (".txt", "office"), (".html", "office"),
            (".odt", "office"),
        ],
    },
    ".xlsx": {
        "category": "office",
        "targets": [
            (".pdf", "office"), (".csv", "office"), (".ods", "office"),
        ],
    },
    ".pptx": {
        "category": "office",
        "targets": [
            (".pdf", "office"), (".odp", "office"),
        ],
    },
    ".odt": {
        "category": "office",
        "targets": [
            (".docx", "office"), (".pdf", "office"), (".txt", "office"),
        ],
    },
    ".csv": {
        "category": "office",
        "targets": [
            (".xlsx", "sheets"), (".pdf", "sheets"), (".ods", "sheets"),
        ],
    },
    # ---------------- Plain text ----------------
    ".txt": {
        "category": "document",
        "targets": [
            (".pdf", "text"), (".docx", "text"), (".html", "text"),
        ],
    },
}


def targets_for(ext):
    """Return the list of (target_ext, engine_key) for an input extension,
    or an empty list when the format is not supported (yet)."""
    entry = REGISTRY.get(ext.lower())
    return list(entry["targets"]) if entry else []


def category_for(ext):
    entry = REGISTRY.get(ext.lower())
    return entry["category"] if entry else None


def engine_for(src_ext, target_ext):
    for t_ext, engine in targets_for(src_ext):
        if t_ext == target_ext.lower():
            return engine
    return None


def supported_inputs():
    return sorted(REGISTRY.keys())
