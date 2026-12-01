# -*- coding: utf-8 -*-
"""
Halo — PDF Engine
=================
PDF is four different jobs wearing one extension, so this engine routes
by target:

  .txt   text extraction (PyMuPDF) — scanned/image-only PDFs are
         detected (no extractable text) and reported honestly; the OCR
         engine handles those.
  .png / .jpg
         page rendering (PyMuPDF) at 200 DPI; multi-page PDFs produce
         one image per page (<name>_p1.png, <name>_p2.png, ...).
  .docx  pdf2docx — editable Word document.
  .xlsx  table extraction (pdfplumber) -> openpyxl workbook, one sheet
         per page that has tables; a page with text but no detected
         table falls back to one cell per text line, so content is
         never silently dropped.
  .pptx  python-pptx — each PDF page becomes a slide carrying its
         extracted text blocks and images, editable in PowerPoint.
"""

import os

from .base import ConversionError, output_path_for

RENDER_DPI = 200


def _open(src):
    try:
        import fitz
    except ImportError as exc:
        raise ConversionError("PyMuPDF is missing from this Halo build.") \
            from exc
    if not os.path.isfile(src):
        raise ConversionError("File not found: %s" % src)
    try:
        return fitz.open(src)
    except Exception as exc:
        raise ConversionError("This PDF could not be opened: %s" % exc) \
            from exc


def to_text(src, out_dir=None):
    doc = _open(src)
    dst = output_path_for(src, ".txt", out_dir)
    pages_text = []
    for page in doc:
        pages_text.append(page.get_text())
    doc.close()
    full = "\n".join(pages_text).strip()
    if not full:
        raise ConversionError(
            "No extractable text — this looks like a scanned PDF. "
            "Use the OCR target (PDF -> TXT via OCR) instead.")
    with open(dst, "w", encoding="utf-8") as f:
        f.write("\n\n".join(t.strip() for t in pages_text if t.strip()))
    return dst


def to_images(src, target_ext, out_dir=None):
    import fitz
    doc = _open(src)
    outs = []
    zoom = RENDER_DPI / 72.0
    matrix = fitz.Matrix(zoom, zoom)
    multi = doc.page_count > 1
    stem_dst = output_path_for(src, target_ext, out_dir)
    for i, page in enumerate(doc):
        if multi:
            base, ext = os.path.splitext(stem_dst)
            dst = "%s_p%d%s" % (base, i + 1, ext)
        else:
            dst = stem_dst
        pix = page.get_pixmap(matrix=matrix)
        if target_ext == ".jpg":
            pix.save(dst, jpg_quality=92)
        else:
            pix.save(dst)
        outs.append(dst)
    doc.close()
    return outs  # image targets may legitimately produce many files


def to_docx(src, out_dir=None):
    try:
        from pdf2docx import Converter
    except ImportError as exc:
        raise ConversionError("pdf2docx is missing from this Halo build.") \
            from exc
    dst = output_path_for(src, ".docx", out_dir)
    try:
        cv = Converter(src)
        try:
            cv.convert(dst)
        finally:
            cv.close()
    except Exception as exc:
        raise ConversionError("PDF -> DOCX failed: %s" % exc) from exc
    if not os.path.isfile(dst) or os.path.getsize(dst) == 0:
        raise ConversionError("PDF -> DOCX produced no output file.")
    return dst


def to_xlsx(src, out_dir=None):
    try:
        import pdfplumber
        from openpyxl import Workbook
    except ImportError as exc:
        raise ConversionError(
            "pdfplumber/openpyxl missing from this Halo build.") from exc
    dst = output_path_for(src, ".xlsx", out_dir)
    wb = Workbook()
    wb.remove(wb.active)
    wrote_any = False
    try:
        with pdfplumber.open(src) as pdf:
            for pno, page in enumerate(pdf.pages, start=1):
                ws = wb.create_sheet("Page %d" % pno)
                row = 1
                tables = page.extract_tables() or []
                for table in tables:
                    for trow in table:
                        for cno, cell in enumerate(trow, start=1):
                            if cell is not None:
                                ws.cell(row=row, column=cno,
                                        value=str(cell).strip())
                        row += 1
                    row += 1  # blank separator between tables
                if not tables:
                    text = page.extract_text() or ""
                    for line in text.splitlines():
                        ws.cell(row=row, column=1, value=line)
                        row += 1
                if row > 1:
                    wrote_any = True
    except ConversionError:
        raise
    except Exception as exc:
        raise ConversionError("PDF -> XLSX failed: %s" % exc) from exc
    if not wrote_any:
        raise ConversionError(
            "No text or tables found — this looks like a scanned PDF.")
    wb.save(dst)
    return dst


def to_pptx(src, out_dir=None):
    try:
        from pptx import Presentation
        from pptx.util import Inches, Pt
    except ImportError as exc:
        raise ConversionError(
            "python-pptx is missing from this Halo build.") from exc
    doc = _open(src)
    dst = output_path_for(src, ".pptx", out_dir)
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    for page in doc:
        slide = prs.slides.add_slide(blank)
        scale_x = 13.333 / page.rect.width
        scale_y = 7.5 / page.rect.height
        scale = min(scale_x, scale_y)
        for block in page.get_text("dict")["blocks"]:
            if block["type"] == 0:  # text block
                lines = []
                size = 12
                for line in block["lines"]:
                    txt = "".join(span["text"] for span in line["spans"])
                    if txt.strip():
                        lines.append(txt)
                        if line["spans"]:
                            size = max(size, int(line["spans"][0]["size"]
                                                 * scale * 1.6))
                if not lines:
                    continue
                x, y, x1, y1 = block["bbox"]
                box = slide.shapes.add_textbox(
                    Inches(x * scale), Inches(y * scale),
                    Inches(max(0.5, (x1 - x) * scale)),
                    Inches(max(0.3, (y1 - y) * scale)))
                tf = box.text_frame
                tf.word_wrap = True
                tf.text = lines[0]
                for extra in lines[1:]:
                    tf.add_paragraph().text = extra
                for para in tf.paragraphs:
                    for run in para.runs:
                        run.font.size = Pt(min(size, 40))
            elif block["type"] == 1:  # image block
                try:
                    xref = block.get("xref", 0)
                    if xref:
                        pix = doc.extract_image(xref)
                        import io
                        from PIL import Image
                        img = Image.open(io.BytesIO(pix["image"]))
                        tmp = io.BytesIO()
                        img.save(tmp, format="PNG")
                        tmp.seek(0)
                        x, y, x1, y1 = block["bbox"]
                        slide.shapes.add_picture(
                            tmp, Inches(x * scale), Inches(y * scale),
                            Inches(max(0.3, (x1 - x) * scale)),
                            Inches(max(0.3, (y1 - y) * scale)))
                except Exception:
                    pass  # a broken embedded image must not kill the deck
    doc.close()
    prs.save(dst)
    if not os.path.isfile(dst) or os.path.getsize(dst) == 0:
        raise ConversionError("PDF -> PPTX produced no output file.")
    return dst


def convert(src, target_ext, out_dir=None):
    target_ext = target_ext.lower()
    if target_ext == ".txt":
        return to_text(src, out_dir)
    if target_ext in (".png", ".jpg"):
        return to_images(src, target_ext, out_dir)
    if target_ext == ".docx":
        return to_docx(src, out_dir)
    if target_ext == ".xlsx":
        return to_xlsx(src, out_dir)
    if target_ext == ".pptx":
        return to_pptx(src, out_dir)
    raise ConversionError("PDF engine cannot write %s" % target_ext)
