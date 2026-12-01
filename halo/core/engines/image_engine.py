# -*- coding: utf-8 -*-
"""
Halo — Image Engine (Pillow)
============================
Real re-encoding of raster images between formats, plus save-as-PDF.
Covers the full consumer image matrix: PNG/JPG/WebP/BMP/TIFF/GIF/ICO
plus HEIC/HEIF (pillow-heif) and AVIF. Transparency is flattened onto
white for formats without alpha (JPG, BMP). ICO output carries the
standard Windows size set. Animated inputs convert from frame one.
"""

import os

from PIL import Image

from .base import ConversionError, output_path_for


def ensure_plugins():
    """Register the HEIF/AVIF openers (small pip plugins) once. A
    missing plugin must only break its own formats, so failures are
    swallowed here and surface as a clear error at convert time."""
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
        if hasattr(pillow_heif, "register_avif_opener"):
            pillow_heif.register_avif_opener()
    except Exception:
        pass
    try:
        import pillow_avif  # noqa: F401  (registers on import)
    except Exception:
        pass


ensure_plugins()

_PIL_FORMATS = {
    ".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP",
    ".bmp": "BMP", ".tif": "TIFF", ".tiff": "TIFF", ".ico": "ICO",
    ".gif": "GIF", ".heic": "HEIF", ".heif": "HEIF", ".avif": "AVIF",
    ".pdf": "PDF",
}
_NO_ALPHA = {".jpg", ".jpeg", ".bmp"}


def _load_raster(src):
    """Open any supported image source as a PIL Image. SVG is vector:
    render it with PyMuPDF at 2x instead of pretending Pillow can."""
    if src.lower().endswith(".svg"):
        import pymupdf
        doc = pymupdf.open(src)
        pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(2, 2))
        return Image.frombytes("RGB", (pix.width, pix.height),
                               pix.samples)
    im = Image.open(src)
    im.load()
    if getattr(im, "is_animated", False):
        im.seek(0)          # animated GIF/WebP -> first frame
    return im


def convert(src, target_ext, out_dir=None, quality=92):
    target_ext = target_ext.lower()
    if target_ext not in _PIL_FORMATS:
        raise ConversionError("Image engine cannot write %s" % target_ext)
    if not os.path.isfile(src):
        raise ConversionError("File not found: %s" % src)
    dst = output_path_for(src, target_ext, out_dir)
    try:
        im = _load_raster(src)
        if target_ext in _NO_ALPHA and im.mode in ("RGBA", "LA", "P"):
            rgba = im.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.split()[3])
            im = bg
        elif target_ext not in (".png", ".tif", ".tiff", ".ico") \
                and im.mode == "P":
            im = im.convert("RGB")
        save_kwargs = {}
        if target_ext in (".jpg", ".jpeg", ".webp",
                          ".heic", ".heif", ".avif"):
            save_kwargs["quality"] = quality
        if target_ext == ".ico":
            # Windows icons must be SQUARE. Feeding Pillow a
            # non-square source makes it emit non-square entries
            # (e.g. 171x256) that the Windows icon loader refuses
            # to open — so pad to a transparent square first.
            rgba = im.convert("RGBA")
            side = max(rgba.size)
            canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            canvas.paste(rgba, ((side - rgba.width) // 2,
                                (side - rgba.height) // 2), rgba)
            im = canvas
            sizes = [(s, s) for s in (16, 24, 32, 48, 64, 128, 256)
                     if s <= side]
            save_kwargs["sizes"] = sizes or [(side, side)]
        im.save(dst, format=_PIL_FORMATS[target_ext], **save_kwargs)
    except ConversionError:
        raise
    except Exception as exc:  # Pillow errors -> user-readable message
        raise ConversionError("Image conversion failed: %s" % exc) from exc
    if not os.path.isfile(dst) or os.path.getsize(dst) == 0:
        raise ConversionError("Conversion produced no output file.")
    return dst
