# Halo

Offline desktop file converter for Windows — drag a file, hold the
activation key, drop it on a format in the radial circle, and it is
really re-encoded on your machine. Nothing is ever uploaded.

**Status:** Phase 1 core complete; the radial widget is now integrated
and wired to real conversions (drop on a segment = a real job). The Phase 0 radial
prototype lives in `prototype/` — see `prototype/README.md` for how to
try it on Windows.

## Run it (Windows, from source)

1. `run_halo.bat` — first run installs the Python requirements and
   downloads the portable tools automatically (next step), then Halo
   starts in the system tray.
2. `setup.bat` — one-time portable tools setup (also run automatically
   by `run_halo.bat` when needed): downloads FFmpeg (GPL build) and
   Tesseract OCR + Arabic/English data into the local `tools\` folder.
   Nothing is installed system-wide and the PATH is never touched;
   Halo finds the binaries in `tools\` first, then on the PATH.
3. Drag any file, hold **Alt** (configurable), drop it on a format in
   the circle — the converted file lands next to the original.

Spreadsheet conversions (XLSX/CSV → PDF/CSV/ODS) work even with no
Office installed, via the built-in sheets engine; when Microsoft
Office or LibreOffice *is* installed, Halo prefers it for fidelity.

## Decisions (locked)

- License: **GPLv3** (bundled FFmpeg is GPL; its license ships with it)
- UI: PySide6 (Qt) — Arabic + English, light + dark themes
- Packaging: PyInstaller **onedir** + Inno Setup installer, built by
  GitHub Actions into Releases; SHA256 hashes published with each release
- The radial drop target always forces the **Copy** drop-effect —
  originals can never be moved, deleted, or turned into shortcuts
- Office conversions use MS Office or LibreOffice **only if already
  installed** (detected, never bundled, never auto-downloaded); the
  settings show a manual "Download LibreOffice" button otherwise
- Tesseract OCR (Arabic + English) is bundled

## Layout

```
halo/
  core/
    registry.py    every supported conversion, one table
    detector.py    file type by content, not by extension
    engines/       image (Pillow) · ffmpeg · pdf · ocr · trace · office
  ui/              main window, radial widget, settings, tray (Phase 1/2)
tools/             bundled binaries (ffmpeg, tesseract, potrace…)
packaging/         PyInstaller spec + Inno Setup script
```

## Engines

| Area       | Tool                                        |
|------------|---------------------------------------------|
| Video/Audio| FFmpeg                                      |
| Images     | Pillow · vtracer (colour SVG) · potrace     |
| PDF        | PyMuPDF · pdf2docx · pdfplumber · python-pptx |
| OCR        | Tesseract (ara + eng)                       |
| Office     | MS Office COM / LibreOffice, if installed   |
