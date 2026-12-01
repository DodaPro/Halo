# Halo

Offline desktop file converter for Windows — drag a file, hold the
activation key, drop it on a format in the radial circle, and it is
**really re-encoded** on your machine. Never a renamed extension,
and nothing is ever uploaded anywhere.

![Halo main window](docs/screenshot.png)

## Download & install

**Option A — the installer (recommended).**
Go to [Releases](https://github.com/DodaPro/Halo/releases), download
`Halo-Setup-<version>.exe`, run it. That is all: FFmpeg, Tesseract
OCR and Pandoc are **bundled inside the installer** — nothing is
downloaded during installation and no Python or git is needed.
The installer adds Halo to your Desktop and Start menu with its
icon, and Halo starts without any console window.

**Option B — one-click setup script (temporary alternative).**
Download the single file [`Halo-Setup.bat`](Halo-Setup.bat) and
double-click it. You pick a folder; the script downloads Halo from
GitHub as a ZIP (no git), installs Python 3.12 if it is missing,
installs the libraries and tools, creates a desktop shortcut and
starts Halo — every step automatic.

Halo lives in the system tray: closing its window with **X** only
hides it (the drag shortcut keeps working); quit fully from the
tray icon's **Exit** menu.

## How to use

1. Drag any file in Explorer.
2. While dragging, hold **Alt** (changeable in Settings to Ctrl+Alt,
   Shift or Ctrl) — the Halo circle appears at your cursor, offering
   every format that file can become.
3. Drop the file on a format segment — it lights up, grows and pops
   out as you hover it. The converted file lands next to the
   original (the original is never moved or deleted: the drop
   always forces a Copy).

You can also drop files on the main window and convert from there,
including batches — conversions run in parallel (up to 3 at once,
light jobs never wait behind heavy ones).

## Supported formats

Full matrices inside each family — anything in a row converts to
everything else in it:

| Family | Formats |
|---|---|
| Images | PNG · JPG · WebP · BMP · TIFF · GIF · ICO · HEIC · HEIF · AVIF (+ PDF, SVG trace, OCR text for PNG/JPG) |
| Video | MP4 · MKV · WebM · MOV · AVI · WMV · FLV · MPG · M4V · 3GP · TS · GIF (+ extract any audio format) |
| Audio | MP3 · WAV · FLAC · OGG · M4A · AAC · Opus · WMA · AIFF · AMR |
| Documents | PDF → DOCX/XLSX/PPTX/TXT/PNG/JPG · MD · RTF · HTML · EPUB · LaTeX · ODT · DOCX · TXT (Pandoc family, incl. → PDF) |
| Subtitles | SRT · VTT · ASS |
| Fonts | TTF · OTF · WOFF · WOFF2 (real outline conversion) |
| Spreadsheets | XLSX · CSV · ODS · PDF — built-in engine, no Office needed |

A note on tracing photos to SVG (PNG/JPG → SVG): vector tracing is
made for logos and flat artwork. A photograph traces into a flat,
poster-style approximation and the file grows — Halo warns you when
it detects a photo, and Settings offers Fast / Balanced / High
detail modes.

## Decisions (locked)

- License: **GPLv3** (bundled FFmpeg is GPL; its license ships with it)
- UI: PySide6 (Qt) — Arabic + English, light + dark themes
- Packaging: PyInstaller **onedir** (no console window) + Inno Setup
  installer, built by GitHub Actions into Releases
- The radial drop target always forces the **Copy** drop-effect —
  originals can never be moved, deleted, or turned into shortcuts
- Office conversions use MS Office or LibreOffice **only if already
  installed** (detected, never bundled, never auto-downloaded); the
  settings show a manual "Download LibreOffice" button otherwise
- Tesseract OCR (Arabic + English) and Pandoc are bundled

## Run from source (developers)

1. Clone or download this repo.
2. `run_halo.bat` — first run installs the Python requirements and
   downloads the portable tools automatically (FFmpeg, Tesseract +
   Arabic/English data, Pandoc — into the local `tools\` folder,
   nothing system-wide), then Halo starts in the system tray.
   `setup.bat` runs the tools step on its own.
3. Cutting a release: push a tag like `v1.0.0` (or run the
   **Release** workflow manually) — GitHub Actions builds
   `Halo-Setup-<version>.exe` and publishes it to Releases.

## Layout

```
halo/
  core/
    registry.py    every supported conversion, one table
    detector.py    file type by content, not by extension
    engines/       image · ffmpeg · pdf · ocr · trace · office ·
                   sheets · text · docs (Pandoc) · font (fontTools)
  ui/              main window, radial widget, settings, tray
tools/             portable binaries (ffmpeg, tesseract, pandoc…)
packaging/         PyInstaller spec + Inno Setup script
prototype/         the Phase 0 radial prototype (proof of concept)
```

## Engines

| Area | Tool |
|---|---|
| Video / Audio / Subtitles | FFmpeg |
| Images | Pillow (+ pillow-heif / AVIF) · vtracer (colour SVG) |
| PDF | PyMuPDF · pdf2docx · pdfplumber · python-pptx |
| Documents | Pandoc (+ PyMuPDF Story for PDF output) |
| Fonts | fontTools (cu2qu/qu2cu outline conversion) |
| OCR | Tesseract (ara + eng) |
| Office | MS Office COM / LibreOffice, if installed |
