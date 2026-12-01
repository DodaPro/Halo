# -*- coding: utf-8 -*-
"""
Halo — OCR Engine (Tesseract, bundled)
======================================
Text from images and scanned PDFs, Arabic + English (the two language
packs ship inside Halo — Tesseract is bundled by product decision).

  image -> .txt   OCR the image directly
  .pdf  -> .txt   render each page (PyMuPDF, 300 DPI) and OCR it;
                  this is the route the PDF engine points to when a
                  PDF has no extractable text

The binary resolves from tools/tesseract inside Halo first, then PATH.
If it is somehow missing, the error says so plainly instead of failing
silently.
"""

import os
import shutil
import subprocess
import sys
import tempfile

from .base import ConversionError, output_path_for

LANGUAGES = "ara+eng"
PDF_OCR_DPI = 300


def find_tesseract():
    """Portable tools/tesseract first (any depth), system PATH second."""
    from .. import tools
    found = tools.find_tesseract()
    if found:
        return found
    raise ConversionError(
        "Tesseract OCR not found: no tesseract binary in Halo's "
        "tools folder and none on the system PATH. Run setup.bat "
        "in the Halo folder once (it downloads Tesseract into "
        "tools\\tesseract), then try again.")


def _ocr_image(tesseract, image_path):
    from .. import tools
    cmd = [tesseract, image_path, "stdout", "-l", LANGUAGES]
    tessdata = tools.find_tessdata()
    if tessdata:
        cmd += ["--tessdata-dir", tessdata]
    proc = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=600)
    if proc.returncode != 0:
        tail = (proc.stderr or "").strip()
        raise ConversionError("OCR failed.%s"
                              % (" (%s)" % tail.splitlines()[-1]
                                 if tail else ""))
    return proc.stdout


def convert(src, target_ext, out_dir=None):
    target_ext = target_ext.lower()
    if target_ext != ".txt":
        raise ConversionError("OCR engine only writes .txt")
    if not os.path.isfile(src):
        raise ConversionError("File not found: %s" % src)
    tesseract = find_tesseract()
    dst = output_path_for(src, ".txt", out_dir)
    src_ext = os.path.splitext(src)[1].lower()

    if src_ext == ".pdf":
        try:
            import fitz
        except ImportError as exc:
            raise ConversionError(
                "PyMuPDF is missing from this Halo build.") from exc
        doc = fitz.open(src)
        texts = []
        with tempfile.TemporaryDirectory(prefix="halo-ocr-") as tmp:
            for i, page in enumerate(doc):
                pix = page.get_pixmap(
                    matrix=fitz.Matrix(PDF_OCR_DPI / 72, PDF_OCR_DPI / 72))
                img_path = os.path.join(tmp, "page%d.png" % (i + 1))
                pix.save(img_path)
                texts.append(_ocr_image(tesseract, img_path))
        doc.close()
        full = "\n\n".join(t.strip() for t in texts).strip()
    else:
        full = _ocr_image(tesseract, src).strip()

    if not full:
        raise ConversionError(
            "OCR found no readable text in this file.")
    with open(dst, "w", encoding="utf-8") as f:
        f.write(full + "\n")
    return dst
