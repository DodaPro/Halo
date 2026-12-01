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


def _trace_vtracer(src, dst):
    import vtracer
    config = vtracer.Config(
        hierarchical="stacked",
        mode="spline",
        filter_speckle=4,
        color_precision=6,
        layer_difference=16,
        corner_threshold=60,
        length_threshold=4.0,
        max_iterations=10,
        splice_threshold=45,
        path_precision=3,
    )
    vtracer.convert_file(src, dst, config=config)


def _find_potrace(app_root):
    exe = "potrace.exe" if sys.platform == "win32" else "potrace"
    bundled = os.path.join(app_root, "tools", "potrace", exe)
    if os.path.isfile(bundled):
        return bundled
    return shutil.which("potrace")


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
    here = os.path.dirname(os.path.abspath(__file__))
    app_root = os.path.abspath(os.path.join(here, "..", "..", ".."))
    try:
        _trace_vtracer(src, dst)
    except ImportError:
        potrace = _find_potrace(app_root)
        if not potrace:
            raise ConversionError(
                "No vector tracer available in this Halo build.")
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
