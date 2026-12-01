# -*- coding: utf-8 -*-
"""
Halo — Docs Engine (Pandoc)
===========================
Document conversion for the Pandoc family: Markdown, RTF, HTML,
EPUB, LaTeX, ODT, DOCX and plain text convert between each other
through the bundled Pandoc binary (tools/pandoc first, PATH second).

PDF output has no LaTeX dependency: Pandoc renders the document to
HTML and PyMuPDF's Story engine lays that HTML out onto A4 pages —
real typeset output for text documents, not a screenshot.
"""

import os
import subprocess
import tempfile

from .base import ConversionError, output_path_for

# Pandoc's "plain" is a WRITE-only format — plain-text files are
# READ as Markdown (a superset that leaves plain text untouched).
_READ_FMT = {
    ".md": "markdown", ".markdown": "markdown",
    ".rtf": "rtf", ".html": "html", ".htm": "html",
    ".epub": "epub", ".tex": "latex",
    ".docx": "docx", ".odt": "odt", ".txt": "markdown",
}
_WRITE_FMT = dict(_READ_FMT, **{".txt": "plain"})


def find_pandoc():
    from .. import tools
    found = tools.find_pandoc()
    if found:
        return found
    raise ConversionError(
        "Pandoc not found: no pandoc binary in Halo's tools folder "
        "and none on the system PATH. Run setup.bat in the Halo "
        "folder once (it downloads Pandoc into tools\\pandoc), "
        "then try again.")


def _run_pandoc(pandoc, args, should_cancel=None):
    proc = subprocess.Popen([pandoc] + args,
                            stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE)
    while proc.poll() is None:
        if should_cancel and should_cancel():
            proc.kill()
            proc.wait()
            raise ConversionError("Conversion cancelled.")
        try:
            proc.wait(timeout=0.2)
        except subprocess.TimeoutExpired:
            pass
    _out, err = proc.communicate()
    if proc.returncode != 0:
        tail = err.decode("utf-8", "replace").strip().splitlines()
        raise ConversionError(
            "Pandoc could not convert this file.%s"
            % (" (%s)" % tail[-1] if tail else ""))


def _to_pdf(pandoc, src, src_fmt, dst, should_cancel):
    """Pandoc -> standalone HTML -> PyMuPDF Story -> A4 PDF."""
    import pymupdf
    with tempfile.TemporaryDirectory(prefix="halo-docs-") as tmp:
        html_path = os.path.join(tmp, "doc.html")
        _run_pandoc(pandoc,
                    ["-f", src_fmt, "-t", "html", "--standalone",
                     "-o", html_path, src],
                    should_cancel)
        with open(html_path, encoding="utf-8") as fh:
            html = fh.read()
    story = pymupdf.Story(html=html)
    mediabox = pymupdf.paper_rect("a4")
    where = mediabox + (48, 48, -48, -48)

    def rectfn(_num, _filled):
        return mediabox, where, pymupdf.Identity

    doc = story.write_with_links(rectfn)
    doc.save(dst, deflate=True)
    doc.close()


def convert(src, target_ext, out_dir=None, should_cancel=None):
    target_ext = target_ext.lower()
    if target_ext not in _WRITE_FMT and target_ext != ".pdf":
        raise ConversionError("Docs engine cannot write %s" % target_ext)
    if not os.path.isfile(src):
        raise ConversionError("File not found: %s" % src)
    from .. import detector
    src_fmt = _READ_FMT.get(detector.detect(src) or "")
    if src_fmt is None:
        raise ConversionError("Docs engine cannot read this file type.")
    pandoc = find_pandoc()
    dst = output_path_for(src, target_ext, out_dir)
    try:
        if target_ext == ".pdf":
            _to_pdf(pandoc, src, src_fmt, dst, should_cancel)
        else:
            args = ["-f", src_fmt, "-t", _WRITE_FMT[target_ext],
                    "-o", dst, src]
            if target_ext in (".html", ".epub"):
                args.insert(4, "--standalone")
            _run_pandoc(pandoc, args, should_cancel)
    except ConversionError:
        _remove_quietly(dst)
        raise
    except Exception as exc:
        _remove_quietly(dst)
        raise ConversionError("Document conversion failed: %s" % exc) \
            from exc
    if not os.path.isfile(dst) or os.path.getsize(dst) == 0:
        _remove_quietly(dst)
        raise ConversionError("Conversion produced no output file.")
    return dst


def _remove_quietly(path):
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass
