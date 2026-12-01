# -*- coding: utf-8 -*-
"""
Halo — PyInstaller spec (onedir, windowed)
==========================================
Build (from the repo root, Windows for a Windows build):

    pyinstaller packaging/halo.spec --distpath dist --workpath build

Produces dist/Halo/Halo.exe plus its _internal folder. The portable
tools/ folder (FFmpeg + Tesseract) is NOT baked in here — the
release workflow copies it next to Halo.exe and Inno Setup ships
the whole folder, so halo/core/tools.py finds it via the frozen
app-root (the folder containing Halo.exe).

console=False: no CMD window ever appears, and closing any terminal
cannot take the app down with it. The app lives in the system tray;
the X button hides the window, Exit in the tray menu quits.
"""

import os

from PyInstaller.utils.hooks import collect_all

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

datas, binaries, hiddenimports = [], [], []
# Lazily-imported engines pull these packages in at runtime; collect
# them fully (code + data + binaries) so a frozen build never misses
# a template or a native extension.
for _pkg in ("docx", "pdf2docx", "vtracer", "pymupdf"):
    _d, _b, _h = collect_all(_pkg)
    datas += _d
    binaries += _b
    hiddenimports += _h

a = Analysis(
    [os.path.join(ROOT, "main.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Halo",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # windowed: no console window, ever
    icon=os.path.join(ROOT, "assets", "halo.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Halo",
)
