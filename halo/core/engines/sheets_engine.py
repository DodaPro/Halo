# -*- coding: utf-8 -*-
"""
Halo — Sheets Engine (built-in spreadsheet conversions, no Office)
==================================================================
The fallback for spreadsheet conversions when neither Microsoft
Office nor LibreOffice is installed (the dispatcher prefers a real
Office suite for fidelity when one exists — see convert.py):

    .xlsx -> .csv   first worksheet, comma-separated
    .xlsx -> .ods   all worksheets (odfpy)
    .xlsx -> .pdf   worksheets rendered as text tables (PyMuPDF)
    .csv  -> .xlsx  values with numeric detection (openpyxl)
    .csv  -> .ods   single sheet (odfpy)
    .csv  -> .pdf   rendered table (PyMuPDF)

Formulas are exported as their last calculated values (openpyxl
data_only) — this engine is a converter, not a spreadsheet app.
"""

import csv
import io
import os

from .base import ConversionError, output_path_for

SUPPORTED = {
    (".xlsx", ".csv"), (".xlsx", ".ods"), (".xlsx", ".pdf"),
    (".csv", ".xlsx"), (".csv", ".ods"), (".csv", ".pdf"),
}


def can_handle(src_ext, target_ext):
    return (src_ext.lower(), target_ext.lower()) in SUPPORTED


def _cell_text(value):
    if value is None:
        return ""
    if isinstance(value, float) and value == int(value):
        return str(int(value))
    return str(value)


def _number_or_text(text):
    try:
        return int(text)
    except (TypeError, ValueError):
        pass
    try:
        return float(text)
    except (TypeError, ValueError):
        return text


def _read_sheets(src):
    """Return [(sheet_name, [[cell, ...], ...]), ...] with raw values."""
    ext = os.path.splitext(src)[1].lower()
    if ext == ".xlsx":
        try:
            from openpyxl import load_workbook
        except ImportError as exc:
            raise ConversionError(
                "openpyxl is not installed (%s). Run run_halo.bat "
                "once so the requirements are installed." % exc) from exc
        wb = load_workbook(src, data_only=True, read_only=True)
        sheets = []
        for ws in wb.worksheets:
            rows = [[c for c in row] for row in ws.iter_rows(values_only=True)]
            sheets.append((ws.title, rows))
        wb.close()
        return sheets
    if ext == ".csv":
        raw = open(src, "rb").read()
        for enc in ("utf-8-sig", "utf-8", "cp1256", "cp1252"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            text = raw.decode("utf-8", errors="replace")
        rows = [row for row in csv.reader(io.StringIO(text))]
        return [("CSV", rows)]
    raise ConversionError("Sheets engine cannot read %s" % ext)


def _to_csv(sheets, src, out_dir):
    out = output_path_for(src, ".csv", out_dir)
    _name, rows = sheets[0]
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        for row in rows:
            writer.writerow([_cell_text(c) for c in row])
    return out


def _to_xlsx(sheets, src, out_dir):
    from openpyxl import Workbook
    wb = Workbook()
    for i, (name, rows) in enumerate(sheets):
        ws = wb.active if i == 0 else wb.create_sheet()
        ws.title = (name or "Sheet")[:31]
        for row in rows:
            ws.append([c if isinstance(c, (int, float)) or c is None
                       else _number_or_text(_cell_text(c)) for c in row])
    out = output_path_for(src, ".xlsx", out_dir)
    wb.save(out)
    return out


def _to_ods(sheets, src, out_dir):
    try:
        from odf.opendocument import OpenDocumentSpreadsheet
        from odf.table import Table, TableRow, TableCell
        from odf.text import P
    except ImportError as exc:
        raise ConversionError(
            "odfpy is not installed (%s). Run run_halo.bat once "
            "so the requirements are installed." % exc) from exc
    doc = OpenDocumentSpreadsheet()
    for name, rows in sheets:
        table = Table(name=(name or "Sheet")[:31])
        for row in rows:
            tr = TableRow()
            for cell in row:
                value = _number_or_text(_cell_text(cell)) \
                    if not isinstance(cell, (int, float)) else cell
                if isinstance(value, (int, float)):
                    tc = TableCell(valuetype="float", value=value)
                    tc.addElement(P(text=str(value)))
                else:
                    tc = TableCell()
                    tc.addElement(P(text=_cell_text(value)))
                tr.addElement(tc)
            table.addElement(tr)
        doc.spreadsheet.addElement(table)
    out = output_path_for(src, ".ods", out_dir)
    doc.save(out)
    return out


def _to_pdf(sheets, src, out_dir):
    try:
        import fitz
    except ImportError as exc:
        raise ConversionError(
            "PyMuPDF is not installed (%s). Run run_halo.bat once "
            "so the requirements are installed." % exc) from exc
    from .text_engine import _find_font, _shape

    lines = []
    for name, rows in sheets:
        lines.append("== %s ==" % name)
        for row in rows:
            lines.append(" | ".join(_cell_text(c) for c in row))
        lines.append("")
    font_path = _find_font()
    font = fitz.Font(fontfile=font_path) if font_path else fitz.Font("helv")
    fontname = "halofont" if font_path else "helv"
    page_w, page_h, margin, size, leading = 842, 595, 40, 10, 15  # landscape
    max_w = page_w - 2 * margin
    wrapped = []
    for raw in lines:
        line = _shape(raw)
        while font.text_length(line, size) > max_w and " " in line:
            cut = line.rfind(" ", 0, len(line) - 1)
            if cut <= 0:
                break
            wrapped.append(line[:cut])
            line = line[cut + 1:]
        wrapped.append(line)
    doc = fitz.open()
    per_page = int((page_h - 2 * margin) // leading)
    for start in range(0, max(len(wrapped), 1), per_page):
        page = doc.new_page(width=page_w, height=page_h)
        y = margin + size
        for line in wrapped[start:start + per_page]:
            if line:
                page.insert_text((margin, y), line, fontname=fontname,
                                 fontfile=font_path, fontsize=size)
            y += leading
    out = output_path_for(src, ".pdf", out_dir)
    doc.save(out)
    doc.close()
    return out


def convert(src, target_ext, out_dir=None):
    target_ext = target_ext.lower()
    src_ext = os.path.splitext(src)[1].lower()
    if not can_handle(src_ext, target_ext):
        raise ConversionError("Sheets engine cannot do %s -> %s"
                              % (src_ext, target_ext))
    if not os.path.isfile(src):
        raise ConversionError("File not found: %s" % src)
    sheets = _read_sheets(src)
    if target_ext == ".csv":
        return _to_csv(sheets, src, out_dir)
    if target_ext == ".xlsx":
        return _to_xlsx(sheets, src, out_dir)
    if target_ext == ".ods":
        return _to_ods(sheets, src, out_dir)
    if target_ext == ".pdf":
        return _to_pdf(sheets, src, out_dir)
    raise ConversionError("Sheets engine cannot write %s" % target_ext)
