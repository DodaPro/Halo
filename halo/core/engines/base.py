# -*- coding: utf-8 -*-
"""Halo — shared engine helpers."""


import os


class ConversionError(Exception):
    """A conversion failure with a message the user can understand."""


def output_path_for(src, target_ext, out_dir=None):
    """Where a conversion result goes: next to the original (or in the
    chosen output folder), named <name><target_ext>. The original is
    NEVER overwritten — on a name clash a numeric suffix is added."""
    folder = out_dir or os.path.dirname(os.path.abspath(src))
    os.makedirs(folder, exist_ok=True)
    stem = os.path.splitext(os.path.basename(src))[0]
    candidate = os.path.join(folder, stem + target_ext)
    n = 1
    while os.path.exists(candidate):
        candidate = os.path.join(folder, "%s_%d%s" % (stem, n, target_ext))
        n += 1
    return candidate
