# -*- coding: utf-8 -*-
"""
Halo — Format Colours
=====================
One colour per format, shared by the radial wheel segments and the
main window's job badges so a format looks the same everywhere.
The palette follows the approved reference design: a rainbow of
flat, friendly colours (red JPG, orange WebP, yellow BMP, lime TIF,
green GIF, teal ICO, sky HEIC, blue HEIF, indigo AVIF, purple PDF,
magenta SVG, pink TXT).
"""

from PySide6.QtGui import QColor

FORMAT_COLORS = {
    ".txt": "#ef6fb0", ".jpg": "#ef4b38", ".jpeg": "#ef4b38",
    ".webp": "#f5851f", ".bmp": "#f6c90e", ".tif": "#b7d929",
    ".tiff": "#b7d929", ".gif": "#4fc24e", ".ico": "#22bfa3",
    ".heic": "#33c3e6", ".heif": "#3f8ef2", ".avif": "#5d5fe0",
    ".pdf": "#a55eea", ".svg": "#dd4fa3", ".png": "#8d99ae",
    ".mp3": "#e76f51", ".wav": "#2a9d8f", ".flac": "#6c8ebf",
    ".ogg": "#7fb069", ".m4a": "#bc6c25", ".aac": "#9b5de5",
    ".opus": "#457b9d", ".wma": "#606c38", ".aiff": "#577590",
    ".amr": "#90a955",
    ".mp4": "#4361ee", ".mkv": "#3a0ca3", ".webm": "#7209b7",
    ".mov": "#4895ef", ".avi": "#4cc9f0", ".wmv": "#277da1",
    ".flv": "#f3722c", ".mpg": "#f8961e", ".m4v": "#3f37c9",
    ".3gp": "#43aa8b", ".ts": "#577590",
    ".docx": "#2b579a", ".xlsx": "#217346", ".pptx": "#d24726",
    ".odt": "#4a6fa5", ".ods": "#5a9367", ".csv": "#43aa8b",
    ".md": "#6c757d", ".rtf": "#8e6cc8", ".html": "#e34c26",
    ".epub": "#7fb069", ".tex": "#3d8bfd",
    ".srt": "#e0a458", ".vtt": "#c77d3f", ".ass": "#a9713a",
    ".ttf": "#5a6c7d", ".otf": "#44546a", ".woff": "#7d8597",
    ".woff2": "#979dac",
}

_FALLBACKS = ["#7d8ca3", "#8d99ae", "#6c8ebf", "#7fb069",
              "#bc6c25", "#9b5de5", "#457b9d", "#606c38"]


def color_for(ext):
    """QColor for a format extension (with or without the dot)."""
    if not ext:
        return QColor(_FALLBACKS[0])
    key = ext.lower()
    if not key.startswith("."):
        key = "." + key
    hex_color = FORMAT_COLORS.get(key)
    if hex_color:
        return QColor(hex_color)
    return QColor(_FALLBACKS[abs(hash(key)) % len(_FALLBACKS)])


def text_on(color):
    """Readable label colour (near-black or white) on top of `color`,
    by perceived luminance — the design uses dark text on the bright
    segments and white on the deep ones."""
    lum = (0.299 * color.red() + 0.587 * color.green()
           + 0.114 * color.blue()) / 255.0
    return QColor("#17181c") if lum > 0.60 else QColor("#ffffff")
