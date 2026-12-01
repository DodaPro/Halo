# -*- coding: utf-8 -*-
"""
Halo — Image Engine (Pillow)
============================
Real re-encoding of raster images between formats, plus save-as-PDF.
Transparency is flattened onto white for formats without alpha (JPG,
BMP). ICO output carries the standard Windows size set.
"""

import os

from PIL import Image

from .base import ConversionError, output_path_for

_PIL_FORMATS = {
    ".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP",
    ".bmp": "BMP", ".tif": "TIFF", ".tiff": "TIFF", ".ico": "ICO",
    ".pdf": "PDF",
}
_NO_ALPHA = {".jpg", ".jpeg", ".bmp"}


def convert(src, target_ext, out_dir=None, quality=92):
    target_ext = target_ext.lower()
    if target_ext not in _PIL_FORMATS:
        raise ConversionError("Image engine cannot write %s" % target_ext)
    if not os.path.isfile(src):
        raise ConversionError("File not found: %s" % src)
    dst = output_path_for(src, target_ext, out_dir)
    try:
        with Image.open(src) as im:
            im.load()
            if target_ext in _NO_ALPHA and im.mode in ("RGBA", "LA", "P"):
                rgba = im.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[3])
                im = bg
            elif target_ext not in (".png", ".tif", ".tiff", ".ico") \
                    and im.mode == "P":
                im = im.convert("RGB")
            save_kwargs = {}
            if target_ext in (".jpg", ".jpeg", ".webp"):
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
