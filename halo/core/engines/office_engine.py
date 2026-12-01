# -*- coding: utf-8 -*-
"""
Halo — Office Engine (detection-based, by product rule)
=======================================================
LibreOffice is NEVER bundled with Halo and NEVER auto-downloaded.
This engine only USES what is already installed on the user's machine:

  1. Microsoft Office (Windows, via COM) — best fidelity for its own
     formats; used when present.
  2. LibreOffice (soffice --headless) — used when present.

If neither exists, the conversion fails with a clear message pointing
to the manual "Download LibreOffice" button in Halo's settings (the
user downloads it themselves — their choice, their machine).
"""

import os
import shutil
import subprocess
import sys
import tempfile

from .base import ConversionError, output_path_for

LIBREOFFICE_URL = "https://www.libreoffice.org/download/download-libreoffice/"

_SOFFICE_FMT = {
    ".pdf": "pdf", ".txt": "txt", ".html": "html", ".odt": "odt",
    ".docx": "docx", ".csv": "csv", ".ods": "ods", ".odp": "odp",
    ".xlsx": "xlsx", ".pptx": "pptx",
}


def find_soffice():
    found = shutil.which("soffice") or shutil.which("libreoffice")
    if found:
        return found
    if sys.platform == "win32":
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.environ.get("ProgramFiles(x86)",
                                    r"C:\Program Files (x86)")):
            cand = os.path.join(base, "LibreOffice", "program",
                                "soffice.exe")
            if os.path.isfile(cand):
                return cand
    return None


def find_ms_office():
    """True when MS Office COM automation is available (Windows only)."""
    if sys.platform != "win32":
        return False
    try:
        import win32com.client  # noqa: F401
        return True
    except ImportError:
        return False


def available():
    """True when a real Office suite can be used (MS Office COM or
    LibreOffice). The dispatcher falls back to the built-in sheets
    engine for spreadsheet routes when this is False."""
    return bool(find_ms_office() or find_soffice())


def detection_report():
    """What the settings screen shows about Office availability."""
    return {
        "ms_office": find_ms_office(),
        "libreoffice": find_soffice(),
        "download_url": LIBREOFFICE_URL,
    }


def _convert_soffice(soffice, src, target_ext, out_dir):
    fmt = _SOFFICE_FMT.get(target_ext)
    if fmt is None:
        raise ConversionError("LibreOffice cannot write %s" % target_ext)
    dst = output_path_for(src, target_ext, out_dir)
    with tempfile.TemporaryDirectory(prefix="halo-office-") as tmp:
        proc = subprocess.run(
            [soffice, "--headless", "--norestore", "--convert-to", fmt,
             "--outdir", tmp, src],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=300)
        produced = os.path.join(
            tmp, os.path.splitext(os.path.basename(src))[0] + target_ext)
        if proc.returncode != 0 or not os.path.isfile(produced):
            tail = (proc.stderr or proc.stdout or "").strip()
            raise ConversionError(
                "LibreOffice could not convert this file.%s"
                % (" (%s)" % tail.splitlines()[-1] if tail else ""))
        shutil.move(produced, dst)
    return dst


def _convert_ms_office(src, target_ext, out_dir):
    """MS Office COM route (Windows). PDF export for Word/Excel/PowerPoint;
    other targets fall through to LibreOffice when available."""
    if target_ext != ".pdf":
        soffice = find_soffice()
        if soffice:
            return _convert_soffice(soffice, src, target_ext, out_dir)
        raise ConversionError(
            "This conversion needs LibreOffice, which is not installed.")
    import win32com.client
    src_ext = os.path.splitext(src)[1].lower()
    dst = output_path_for(src, target_ext, out_dir)
    app_names = {".docx": "Word.Application", ".xlsx": "Excel.Application",
                 ".pptx": "PowerPoint.Application"}
    app_name = app_names.get(src_ext)
    if app_name is None:
        raise ConversionError("MS Office cannot open %s" % src_ext)
    app = win32com.client.Dispatch(app_name)
    app.Visible = False
    try:
        if src_ext == ".docx":
            doc = app.Documents.Open(os.path.abspath(src), ReadOnly=True)
            try:
                doc.ExportAsFixedFormat(os.path.abspath(dst), 17)  # PDF
            finally:
                doc.Close(False)
        elif src_ext == ".xlsx":
            book = app.Workbooks.Open(os.path.abspath(src), ReadOnly=True)
            try:
                book.ExportAsFixedFormat(0, os.path.abspath(dst))  # PDF
            finally:
                book.Close(False)
        else:
            deck = app.Presentations.Open(os.path.abspath(src),
                                          ReadOnly=True, WithWindow=False)
            try:
                deck.SaveAs(os.path.abspath(dst), 32)  # PDF
            finally:
                deck.Close()
    finally:
        app.Quit()
    if not os.path.isfile(dst) or os.path.getsize(dst) == 0:
        raise ConversionError("MS Office produced no output file.")
    return dst


def convert(src, target_ext, out_dir=None):
    target_ext = target_ext.lower()
    if not os.path.isfile(src):
        raise ConversionError("File not found: %s" % src)
    if find_ms_office():
        return _convert_ms_office(src, target_ext, out_dir)
    soffice = find_soffice()
    if soffice:
        return _convert_soffice(soffice, src, target_ext, out_dir)
    raise ConversionError(
        "No Office suite found on this computer. Halo uses Microsoft "
        "Office or LibreOffice for document conversions when one of "
        "them is installed. You can download LibreOffice yourself from "
        "the button in Settings > Office engine.")
