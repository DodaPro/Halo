# -*- coding: utf-8 -*-
"""
Halo — Text Engine
==================
Plain-text conversions, built in (no external suite needed):

    .txt -> .pdf    PyMuPDF, paginated A4 (Arabic shaped when possible)
    .txt -> .docx   python-docx, one paragraph per line
    .txt -> .html   simple standalone page

This is the route the Phase 0 tester asked for first (drag a .txt,
drop on PDF / Word) — it must work even with no Office installed.
"""

import glob
import html
import os
import re
import sys

from .base import ConversionError, output_path_for

_ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")


def _read_text(src):
    raw = open(src, "rb").read()
    for enc in ("utf-8-sig", "utf-8", "cp1256", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _has_arabic(text):
    return bool(_ARABIC.search(text))


def _find_font():
    """A TTF that can render Arabic if the text needs it (plus Latin)."""
    candidates = []
    if sys.platform == "win32":
        fonts = os.path.join(os.environ.get("WINDIR", r"C:\Windows"),
                             "Fonts")
        candidates += [os.path.join(fonts, n) for n in
                       ("arial.ttf", "tahoma.ttf", "times.ttf")]
    else:
        for pat in ("/usr/share/fonts/**/NotoNaskhArabic*.ttf",
                    "/usr/share/fonts/**/Amiri*.ttf",
                    "/usr/share/fonts/**/DejaVuSans.ttf",
                    "/usr/share/fonts/**/*.ttf"):
            candidates += sorted(glob.glob(pat, recursive=True))
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def _shape(line):
    """Shape Arabic for PDF rendering (joining + bidi). If the optional
    helpers are missing, return the line unchanged — the text is still
    embedded, just unshaped."""
    if not _has_arabic(line):
        return line
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(line))
    except Exception:
        return line


def _to_pdf(src, target_ext, out_dir):
    try:
        import fitz  # PyMuPDF
    except ImportError as exc:
        raise ConversionError(
            "PyMuPDF is not installed (%s). Run run_halo.bat once "
            "so Halo's requirements are installed, then try again."
            % exc) from exc

    text = _read_text(src)
    out = output_path_for(src, target_ext, out_dir)
    font_path = _find_font()
    font = fitz.Font(fontfile=font_path) if font_path else fitz.Font("helv")
    fontname = "halofont" if font_path else "helv"

    page_w, page_h, margin, size, leading = 595, 842, 56, 11.5, 17
    max_w = page_w - 2 * margin
    lines = []
    for raw_line in text.splitlines() or [""]:
        shaped = _shape(raw_line)
        # word-wrap the (possibly shaped) line to the page width
        words, cur = shaped.split(" "), ""
        for w in words:
            trial = (cur + " " + w).strip()
            if font.text_length(trial, size) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)

    doc = fitz.open()
    per_page = int((page_h - 2 * margin) // leading)
    for start in range(0, max(len(lines), 1), per_page):
        page = doc.new_page(width=page_w, height=page_h)
        y = margin + size
        for line in lines[start:start + per_page]:
            if line:
                rtl = bool(_ARABIC.search(line))
                x = margin
                if rtl:  # right-align shaped Arabic lines
                    x = page_w - margin - font.text_length(line, size)
                page.insert_text((x, y), line, fontname=fontname,
                                 fontfile=font_path, fontsize=size)
            y += leading
    doc.save(out)
    doc.close()
    return out


def _to_docx(src, target_ext, out_dir):
    try:
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH
    except ImportError as exc:
        raise ConversionError(
            "python-docx is not installed (%s). Run run_halo.bat "
            "once so Halo's requirements are installed, then try "
            "again." % exc) from exc

    text = _read_text(src)
    doc = Document()
    for line in text.splitlines():
        para = doc.add_paragraph(line)
        if _has_arabic(line):
            para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            ppr = para._p.get_or_add_pPr()
            from docx.oxml.ns import qn
            bidi = ppr.makeelement(qn("w:bidi"), {})
            ppr.append(bidi)
    out = output_path_for(src, target_ext, out_dir)
    doc.save(out)
    return out


def _to_html(src, target_ext, out_dir):
    text = _read_text(src)
    rtl = _has_arabic(text)
    body = "\n".join("<p>%s</p>" % (html.escape(line) or "&nbsp;")
                     for line in text.splitlines())
    page = ("<!DOCTYPE html>\n<html lang=\"%s\" dir=\"%s\">\n"
            "<head><meta charset=\"utf-8\"><title>%s</title></head>\n"
            "<body>\n%s\n</body>\n</html>\n"
            % ("ar" if rtl else "en", "rtl" if rtl else "ltr",
               html.escape(os.path.splitext(
                   os.path.basename(src))[0]), body))
    out = output_path_for(src, target_ext, out_dir)
    with open(out, "w", encoding="utf-8") as f:
        f.write(page)
    return out


def convert(src, target_ext, out_dir=None):
    target_ext = target_ext.lower()
    if target_ext == ".pdf":
        return _to_pdf(src, target_ext, out_dir)
    if target_ext == ".docx":
        return _to_docx(src, target_ext, out_dir)
    if target_ext == ".html":
        return _to_html(src, target_ext, out_dir)
    raise ConversionError("Text -> %s is not supported."
                          % target_ext.upper().lstrip("."))
