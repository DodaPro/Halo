# -*- coding: utf-8 -*-
"""
Halo — Trace Engine (raster -> SVG vector)
==========================================
Real vectorization, not an embedded bitmap:
  * colour images  -> vtracer (stacked coloured shapes)
  * if vtracer is unavailable, falls back to potrace on a binarized
    copy (line-art result) when a potrace binary ships in tools/

Output is a genuine .svg of paths that stays sharp at any size.
"""

import os
import shutil
import subprocess
import sys
import tempfile

from .base import ConversionError, output_path_for


# Tracing cost grows steeply with pixel count and colour complexity:
# a 3000x2000 photo took ~52 s and a 3.9 MB SVG with the first preset.
# The trace only needs the image's shapes and colours, not its full
# resolution (the SVG scales infinitely), so large inputs are first
# downscaled to this cap — the same photo then traces in ~2.6 s with a
# 775 KB SVG and smoother gradients thanks to the finer colour steps.
_TRACE_MAX_DIM = 1024


def _trace_vtracer(src, dst):
    import vtracer
    from PIL import Image
    config = vtracer.Config(
        hierarchical="stacked",
        mode="spline",
        filter_speckle=4,
        color_precision=7,
        layer_difference=12,
        corner_threshold=60,
        length_threshold=3.5,
        max_iterations=10,
        splice_threshold=45,
        path_precision=3,
    )
    with Image.open(src) as im:
        if max(im.size) <= _TRACE_MAX_DIM:
            vtracer.convert_file(src, dst, config=config)
            return
        work = im.convert("RGBA")
        work.thumbnail((_TRACE_MAX_DIM, _TRACE_MAX_DIM), Image.LANCZOS)
    with tempfile.TemporaryDirectory(prefix="halo-trace-") as tmp:
        prep = os.path.join(tmp, "prep.png")
        work.save(prep)
        vtracer.convert_file(prep, dst, config=config)


def _find_potrace():
    from .. import tools
    return tools.find_potrace()


def _trace_potrace(potrace, src, dst):
    from PIL import Image
    with tempfile.TemporaryDirectory(prefix="halo-trace-") as tmp:
        pbm = os.path.join(tmp, "bw.pbm")
        with Image.open(src) as im:
            im.convert("L").point(lambda v: 0 if v < 160 else 255,
                                  mode="1").save(pbm)
        proc = subprocess.run([potrace, pbm, "-s", "-o", dst],
                              capture_output=True, text=True,
                              encoding="utf-8", errors="replace",
                              timeout=300)
        if proc.returncode != 0:
            raise ConversionError("Vector tracing failed.")


def convert(src, target_ext, out_dir=None):
    target_ext = target_ext.lower()
    if target_ext != ".svg":
        raise ConversionError("Trace engine only writes .svg")
    if not os.path.isfile(src):
        raise ConversionError("File not found: %s" % src)
    dst = output_path_for(src, ".svg", out_dir)
    try:
        _trace_vtracer(src, dst)
    except ImportError as exc:
        potrace = _find_potrace()
        if not potrace:
            raise ConversionError(
                "Vector tracer unavailable: the vtracer Python "
                "package could not be imported (%s) and no potrace "
                "binary was found. Run run_halo.bat once so the "
                "requirements are installed, then try again." % exc)
        _trace_potrace(potrace, src, dst)
    except ConversionError:
        raise
    except Exception as exc:
        raise ConversionError("Vector tracing failed: %s" % exc) from exc
    if not os.path.isfile(dst) or os.path.getsize(dst) == 0:
        raise ConversionError("Vector tracing produced no output file.")
    with open(dst, encoding="utf-8", errors="replace") as f:
        if "<svg" not in f.read(4096):
            raise ConversionError("Vector tracing produced invalid SVG.")
    return dst
