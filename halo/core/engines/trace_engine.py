# -*- coding: utf-8 -*-
"""
Halo — Trace Engine (raster -> SVG vector)
==========================================
Real vectorization, not an embedded bitmap:
  * colour images  -> vtracer (stacked coloured shapes)
  * if vtracer is unavailable, falls back to potrace on a binarized
    copy (line-art result) when a potrace binary ships in tools/

Output is a genuine .svg of paths that stays sharp at any size.

Honest scope: tracing reproduces an image as a stack of flat colour
shapes. That is the right tool for logos, icons and flat illustration.
A photograph (or photo-like AI art) has continuous gradients, film
grain and thousands of colours; its trace is always an approximation
— smoother with the "high" quality mode, at the cost of a much larger
SVG and a longer wait. The UI warns about this when analyze_image()
classifies the source as photographic.

Quality modes (chosen in Settings, passed in by the dispatcher):
  fast      small trace size, few colour steps — quick preview
  balanced  the default middle ground
  high      larger trace size, more colours, finer gradient steps

Flat artwork (few colours) gets crisper corners and palette-safe
downscaling instead of the photo smoothing treatment.
"""

import os
import subprocess
import tempfile

from .base import ConversionError, output_path_for
from .image_engine import ensure_plugins

ensure_plugins()

_QUALITIES = {
    "fast":     dict(cap=800,  color_precision=6, layer_difference=16,
                     length_threshold=4.0, corner_threshold=60,
                     filter_speckle=4),
    "balanced": dict(cap=1024, color_precision=7, layer_difference=12,
                     length_threshold=3.5, corner_threshold=60,
                     filter_speckle=4),
    "high":     dict(cap=2048, color_precision=8, layer_difference=8,
                     length_threshold=2.5, corner_threshold=50,
                     filter_speckle=2),
}

# A 256px sample of a photograph holds thousands of distinct colours;
# a logo or flat illustration holds a few hundred at most.
_PHOTO_COLOR_THRESHOLD = 1500


def analyze_image(src):
    """Classify a raster image as photographic or flat artwork by
    counting distinct colours in a small sample. Returns a dict with
    keys: photo (bool), colors (int), width, height. Never raises —
    an unreadable image reports photo=False and lets convert() fail
    with the real error."""
    info = {"photo": False, "colors": 0, "width": 0, "height": 0}
    try:
        from PIL import Image
        with Image.open(src) as im:
            info["width"], info["height"] = im.size
            sample = im.convert("RGB")
            sample.thumbnail((256, 256))
            colors = sample.getcolors(256 * 256)
            info["colors"] = len(colors) if colors else 256 * 256
            info["photo"] = info["colors"] > _PHOTO_COLOR_THRESHOLD
    except Exception:
        pass
    return info


def _trace_vtracer(src, dst, quality="balanced"):
    import vtracer
    from PIL import Image
    preset = dict(_QUALITIES.get(quality, _QUALITIES["balanced"]))
    photo = analyze_image(src)["photo"]
    if not photo:
        # Flat artwork: keep corners crisp, follow edges closely, and
        # clean anti-aliasing speckle a little harder.
        preset["corner_threshold"] = 35
        preset["length_threshold"] = min(preset["length_threshold"], 2.0)
        preset["filter_speckle"] = max(preset["filter_speckle"], 6)
    cap = preset.pop("cap")
    config = vtracer.Config(
        hierarchical="stacked",
        mode="spline",
        splice_threshold=45,
        max_iterations=10,
        path_precision=3,
        **preset)
    with Image.open(src) as im:
        if max(im.size) <= cap:
            vtracer.convert_file(src, dst, config=config)
            return
        work = im.convert("RGBA")
        # Photos downscale smoothly; flat art downscales by nearest
        # neighbour so its palette is not polluted with halo colours.
        method = Image.LANCZOS if photo else Image.NEAREST
        work.thumbnail((cap, cap), method)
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


def convert(src, target_ext, out_dir=None, quality="balanced"):
    target_ext = target_ext.lower()
    if target_ext != ".svg":
        raise ConversionError("Trace engine only writes .svg")
    if not os.path.isfile(src):
        raise ConversionError("File not found: %s" % src)
    if quality not in _QUALITIES:
        quality = "balanced"
    dst = output_path_for(src, ".svg", out_dir)
    try:
        _trace_vtracer(src, dst, quality=quality)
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
