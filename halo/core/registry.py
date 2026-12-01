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
    ffmpeg  video / audio / subtitle re-encoding
    pdf     PyMuPDF / pdf2docx / pdfplumber / python-pptx document work
    ocr     Tesseract OCR -> text
    office  MS Office (COM) or LibreOffice (soffice), detection-based
    text    built-in plain-text work (PyMuPDF / python-docx)
    sheets  built-in spreadsheet work (openpyxl / odfpy) — the
            no-Office fallback for spreadsheet routes
    docs    Pandoc document conversion (md/rtf/html/epub/tex family)
    font    fontTools font conversion (ttf/otf/woff/woff2)
"""

# ---------------------------------------------------------------------------
# Format families — full matrices inside each family
# ---------------------------------------------------------------------------
_IMAGE_FORMATS = [".png", ".jpg", ".webp", ".bmp", ".tif", ".gif",
                  ".ico", ".heic", ".heif", ".avif"]
_VIDEO_FORMATS = [".mp4", ".mkv", ".webm", ".mov", ".avi", ".wmv",
                  ".flv", ".mpg", ".m4v", ".3gp", ".ts"]
_AUDIO_FORMATS = [".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac",
                  ".opus", ".wma", ".aiff", ".amr"]
_SUBTITLE_FORMATS = [".srt", ".vtt", ".ass"]
_FONT_FORMATS = [".ttf", ".otf", ".woff", ".woff2"]
# Pandoc document family (PDF target is rendered via HTML + PyMuPDF)
_DOC_FORMATS = [".md", ".rtf", ".html", ".epub", ".tex", ".odt",
                ".docx", ".txt"]


def _image_targets(src):
    out = [(t, "image") for t in _IMAGE_FORMATS if t != src]
    out.append((".pdf", "image"))
    out.append((".svg", "trace"))
    if src in (".png", ".jpg"):
        out.append((".txt", "ocr"))
    return out


def _video_targets(src):
    out = [(t, "ffmpeg") for t in _VIDEO_FORMATS if t != src]
    out.append((".gif", "ffmpeg"))
    out += [(t, "ffmpeg") for t in _AUDIO_FORMATS]   # audio extraction
    return out


def _audio_targets(src):
    return [(t, "ffmpeg") for t in _AUDIO_FORMATS if t != src]


def _subtitle_targets(src):
    return [(t, "ffmpeg") for t in _SUBTITLE_FORMATS if t != src]


def _font_targets(src):
    return [(t, "font") for t in _FONT_FORMATS if t != src]


def _doc_targets(src):
    return [(t, "docs") for t in _DOC_FORMATS if t != src] + \
           [(".pdf", "docs")]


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
    # ---------------- Office documents ----------------
    ".docx": {
        "category": "office",
        "targets": [
            (".pdf", "office"), (".txt", "office"), (".html", "office"),
            (".odt", "office"),
            # Pandoc family routes (no Office suite needed)
            (".md", "docs"), (".epub", "docs"), (".rtf", "docs"),
            (".tex", "docs"),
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
            (".md", "docs"), (".epub", "docs"), (".rtf", "docs"),
            (".tex", "docs"), (".html", "docs"),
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
            (".md", "docs"), (".odt", "docs"), (".epub", "docs"),
            (".rtf", "docs"), (".tex", "docs"),
        ],
    },
}

# Family rows (generated — one line per family, full matrix inside)
for _ext in _IMAGE_FORMATS:
    REGISTRY[_ext] = {"category": "image", "targets": _image_targets(_ext)}
for _ext in _VIDEO_FORMATS:
    REGISTRY[_ext] = {"category": "video", "targets": _video_targets(_ext)}
for _ext in _AUDIO_FORMATS:
    REGISTRY[_ext] = {"category": "audio", "targets": _audio_targets(_ext)}
for _ext in _SUBTITLE_FORMATS:
    REGISTRY[_ext] = {"category": "subtitle",
                      "targets": _subtitle_targets(_ext)}
for _ext in _FONT_FORMATS:
    REGISTRY[_ext] = {"category": "font", "targets": _font_targets(_ext)}
for _ext in (".md", ".rtf", ".html", ".epub", ".tex"):
    REGISTRY[_ext] = {"category": "document", "targets": _doc_targets(_ext)}

REGISTRY[".svg"] = {
    "category": "image",
    "targets": [
        (".png", "image"), (".jpg", "image"), (".pdf", "image"),
        (".webp", "image"), (".bmp", "image"),
    ],
}

# Alias rows (.jpeg == .jpg, .tiff == .tif, .htm == .html,
# .markdown == .md) — same conversions, own extension kept as source.
for _alias, _of in ((".jpeg", ".jpg"), (".tiff", ".tif"),
                    (".htm", ".html"), (".markdown", ".md")):
    _src = REGISTRY[_of]
    REGISTRY[_alias] = {"category": _src["category"],
                        "targets": list(_src["targets"])}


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
