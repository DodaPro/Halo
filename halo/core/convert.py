# -*- coding: utf-8 -*-
"""
Halo — Conversion Dispatcher
============================
One entry point for every conversion in the app:

    convert_file(src, target_ext, out_dir=None,
                 progress_cb=None, should_cancel=None)

It detects the file's real type, looks the route up in the registry,
and hands the job to the right engine. Engines are imported lazily so
a missing optional component (e.g. Tesseract not yet installed) only
breaks its own conversions, never the whole app.
"""

import os

from . import detector, registry
from .engines.base import ConversionError


def convert_file(src, target_ext, out_dir=None, progress_cb=None,
                 should_cancel=None, options=None):
    if not os.path.isfile(src):
        raise ConversionError("File not found: %s" % src)
    target_ext = target_ext.lower()
    src_ext = detector.detect(src)
    if src_ext is None:
        raise ConversionError("This file type is not recognized.")
    if src_ext == target_ext:
        raise ConversionError("The file is already in %s format."
                              % target_ext.upper().lstrip("."))
    engine = registry.engine_for(src_ext, target_ext)
    if engine is None:
        raise ConversionError(
            "%s -> %s is not supported yet."
            % (src_ext.upper().lstrip("."), target_ext.upper().lstrip(".")))

    if engine == "image":
        from .engines import image_engine
        return image_engine.convert(src, target_ext, out_dir=out_dir)
    if engine == "ffmpeg":
        from .engines import ffmpeg_engine
        return ffmpeg_engine.convert(src, target_ext, out_dir=out_dir,
                                     progress_cb=progress_cb,
                                     should_cancel=should_cancel)
    if engine == "pdf":
        from .engines import pdf_engine
        return pdf_engine.convert(src, target_ext, out_dir=out_dir)
    if engine == "ocr":
        from .engines import ocr_engine
        return ocr_engine.convert(src, target_ext, out_dir=out_dir)
    if engine == "trace":
        from .engines import trace_engine
        return trace_engine.convert(
            src, target_ext, out_dir=out_dir,
            quality=(options or {}).get("svg_quality", "balanced"))
    if engine == "office":
        from .engines import office_engine, sheets_engine
        if office_engine.available():
            return office_engine.convert(src, target_ext, out_dir=out_dir)
        # No Office suite on this machine: spreadsheet routes still
        # work through the built-in sheets engine (lower fidelity,
        # but a real conversion). Other document routes raise the
        # office engine's clear "no suite found" message.
        if sheets_engine.can_handle(src_ext, target_ext):
            return sheets_engine.convert(src, target_ext, out_dir=out_dir)
        return office_engine.convert(src, target_ext, out_dir=out_dir)
    if engine == "sheets":
        from .engines import sheets_engine
        return sheets_engine.convert(src, target_ext, out_dir=out_dir)
    if engine == "text":
        from .engines import text_engine
        return text_engine.convert(src, target_ext, out_dir=out_dir)
    if engine == "docs":
        from .engines import docs_engine
        return docs_engine.convert(src, target_ext, out_dir=out_dir,
                                   should_cancel=should_cancel)
    if engine == "font":
        from .engines import font_engine
        return font_engine.convert(src, target_ext, out_dir=out_dir)
    raise ConversionError("No engine named '%s'." % engine)
