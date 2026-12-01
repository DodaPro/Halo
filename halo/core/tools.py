# -*- coding: utf-8 -*-
"""
Halo — External Tool Locator
============================
One place that finds the external binaries Halo needs (FFmpeg,
Tesseract, Potrace). Resolution order:

  1. Halo's own portable tools/ folder (next to the app), searched
     RECURSIVELY — the setup script drops binaries there, and their
     exact subfolder layout must not matter.
  2. The system PATH.

The tools/ folder is populated by setup.bat (tools/setup_tools.ps1),
which downloads the binaries on first run — a plain `git pull` copy of
Halo therefore becomes fully working after one run of run_halo.bat,
with nothing added to the system PATH and nothing installed globally.

HALO_APP_ROOT overrides the app root (used by tests).
"""

import os
import shutil
import sys


def app_root():
    override = os.environ.get("HALO_APP_ROOT")
    if override:
        return os.path.abspath(override)
    if getattr(sys, "frozen", False):
        # PyInstaller build: tools/ sits next to Halo.exe (the Inno
        # installer places it there), NOT inside the _internal folder
        # where this module's __file__ points.
        return os.path.dirname(os.path.abspath(sys.executable))
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.abspath(os.path.join(here, "..", ".."))


def _exe_name(name):
    return name + ".exe" if sys.platform == "win32" else name


def find_binary(name, subdir):
    """Find `name` inside tools/<subdir>/ (any depth), else on PATH.
    Returns the full path or None."""
    exe = _exe_name(name)
    base = os.path.join(app_root(), "tools", subdir)
    if os.path.isdir(base):
        direct = os.path.join(base, exe)
        if os.path.isfile(direct):
            return direct
        for dirpath, _dirs, files in os.walk(base):
            if exe in files:
                return os.path.join(dirpath, exe)
    return shutil.which(name)


def find_ffmpeg():
    return find_binary("ffmpeg", "ffmpeg")


def find_tesseract():
    return find_binary("tesseract", "tesseract")


def find_potrace():
    return find_binary("potrace", "potrace")


def find_pandoc():
    return find_binary("pandoc", "pandoc")


def find_tessdata():
    """Directory holding ara.traineddata + eng.traineddata, preferring
    the bundled copy (the OCR engine passes it via --tessdata-dir so a
    portable Tesseract works regardless of its own layout)."""
    base = os.path.join(app_root(), "tools", "tesseract")
    if os.path.isdir(base):
        for dirpath, _dirs, files in os.walk(base):
            if "ara.traineddata" in files and "eng.traineddata" in files:
                return dirpath
    return None
