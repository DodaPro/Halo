# -*- coding: utf-8 -*-
"""
Halo — Font Engine (fontTools)
==============================
Real font conversion between TTF, OTF, WOFF and WOFF2:

  * WOFF/WOFF2 are container flavours — fontTools re-wraps the same
    outlines (WOFF2 needs the small `brotli` package).
  * OTF -> TTF converts CFF (cubic) outlines to TrueType (quadratic)
    with Cu2QuPen; TTF -> OTF converts the other way with Qu2CuPen
    into a freshly built CFF table. Both are genuine outline
    conversions, never a renamed file.
"""

import os

from .base import ConversionError, output_path_for

_FLAVORS = {".woff": "woff", ".woff2": "woff2"}


def _is_cff(font):
    return "CFF " in font or font.sfntVersion == "OTTO"


def _cff_to_glyf(font):
    """Replace the CFF table with TrueType glyf outlines."""
    from fontTools.pens.cu2quPen import Cu2QuPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import newTable

    glyph_order = font.getGlyphOrder()
    glyph_set = font.getGlyphSet()
    glyphs = {}
    for name in glyph_order:
        pen = TTGlyphPen(None)
        cu2qu = Cu2QuPen(pen, 1.0, reverse_direction=True)
        glyph_set[name].draw(cu2qu)
        glyphs[name] = pen.glyph()

    glyf = newTable("glyf")
    glyf.glyphOrder = glyph_order
    glyf.glyphs = glyphs
    for glyph in glyphs.values():
        glyph.recalcBounds(glyf)
    font["glyf"] = glyf
    font["loca"] = newTable("loca")
    maxp = newTable("maxp")
    maxp.tableVersion = 0x00010000
    maxp.maxZones = 1
    maxp.numGlyphs = len(glyph_order)
    maxp.recalc(font)
    # recalc leaves some 1.0 fields unset for instruction-less
    # glyphs; the compiler requires every one of them present.
    for field in ("maxPoints", "maxContours", "maxCompositePoints",
                  "maxCompositeContours", "maxTwilightPoints",
                  "maxStorage", "maxFunctionDefs", "maxInstructionDefs",
                  "maxStackElements", "maxSizeOfInstructions",
                  "maxComponentElements", "maxComponentDepth"):
        if not hasattr(maxp, field):
            setattr(maxp, field, 0)
    font["maxp"] = maxp
    if "CFF " in font:
        del font["CFF "]
    if "VORG" in font:
        del font["VORG"]
    font.sfntVersion = "\x00\x01\x00\x00"


def _glyf_to_cff(font):
    """Replace TrueType glyf outlines with a built CFF table."""
    from fontTools.cffLib import (CharStrings, GlobalSubrsIndex,
                                  PrivateDict, TopDict, TopDictIndex)
    from fontTools.cffLib import CFFFontSet
    from fontTools.pens.qu2cuPen import Qu2CuPen
    from fontTools.pens.t2CharStringPen import T2CharStringPen
    from fontTools.ttLib import newTable

    glyph_order = font.getGlyphOrder()
    glyph_set = font.getGlyphSet()
    head = font["head"]
    name = "HaloConverted"
    try:
        for record in font["name"].names:
            if record.nameID == 4:
                name = record.toUnicode().replace(" ", "")
                break
    except Exception:
        pass

    private = PrivateDict()
    private.BlueScale = 0.039625
    private.BlueShift = 7
    private.BlueFuzz = 1
    gsubrs = GlobalSubrsIndex()
    charstrings = CharStrings(None, list(glyph_order), gsubrs,
                              private, None, None)
    for gname in glyph_order:
        glyph = glyph_set[gname]
        pen = T2CharStringPen(glyph.width, glyph_set)
        qu2cu = Qu2CuPen(pen, 1.0, reverse_direction=True)
        glyph.draw(qu2cu)
        charstrings[gname] = pen.getCharString(private, gsubrs)

    top = TopDict()
    top.FontName = name
    top.FullName = name
    top.FontBBox = (head.xMin, head.yMin, head.xMax, head.yMax)
    top.charset = list(glyph_order)
    top.Private = private
    top.CharStrings = charstrings

    cff_font = CFFFontSet()
    cff_font.fontNames = [name]
    cff_font.major = 1
    cff_font.minor = 0
    cff_font.GlobalSubrs = gsubrs
    cff_font.topDictIndex = TopDictIndex()
    cff_font.topDictIndex.items = [top]

    table = newTable("CFF ")
    table.cff = cff_font
    font["CFF "] = table
    maxp = newTable("maxp")
    maxp.tableVersion = 0x00005000
    maxp.numGlyphs = len(glyph_order)
    font["maxp"] = maxp
    for tag in ("glyf", "loca", "fpgm", "prep", "cvt ", "gasp"):
        if tag in font:
            del font[tag]
    font.sfntVersion = "OTTO"


def convert(src, target_ext, out_dir=None):
    target_ext = target_ext.lower()
    if target_ext not in (".ttf", ".otf", ".woff", ".woff2"):
        raise ConversionError("Font engine cannot write %s" % target_ext)
    if not os.path.isfile(src):
        raise ConversionError("File not found: %s" % src)
    try:
        from fontTools.ttLib import TTFont
    except ImportError as exc:
        raise ConversionError(
            "The fontTools package is missing. Reinstall Halo's "
            "requirements (run run_halo.bat once) and try again."
        ) from exc
    dst = output_path_for(src, target_ext, out_dir)
    try:
        font = TTFont(src)
        want_cff = target_ext == ".otf"
        if _is_cff(font) and not want_cff and target_ext == ".ttf":
            _cff_to_glyf(font)
        elif not _is_cff(font) and want_cff:
            _glyf_to_cff(font)
        font.flavor = _FLAVORS.get(target_ext)
        font.save(dst)
        font.close()
    except ConversionError:
        raise
    except Exception as exc:
        raise ConversionError("Font conversion failed: %s" % exc) from exc
    if not os.path.isfile(dst) or os.path.getsize(dst) == 0:
        raise ConversionError("Conversion produced no output file.")
    return dst
