# Halo

**Drag a file, hold `Alt`, drop it on a format — converted. Really converted.**

Halo is a free, open-source, fully offline file converter for Windows.
Hold any file with the mouse, press the activation key, and a colourful
radial wheel appears under your cursor offering every format that file
can become. Drop the file on a format and Halo re-encodes it on your
machine — never a renamed extension, never an upload, no accounts,
no ads, no telemetry.

![Halo main window](docs/screenshot.png)

> **بالعربي:** هالو محوّل ملفات مجاني يعمل بدون إنترنت تمامًا. امسك أي ملف
> بالماوس ودوس `Alt`، هتظهر دايرة ملوّنة عند المؤشر فيها كل الصيغ اللي
> الملف يقدر يتحوّل لها. سيّب الملف على الصيغة اللي عاوزها وهيتحوّل
> فعليًا على جهازك — من غير رفع لأي سيرفر ومن غير تغيير امتداد وخلاص.
> التحميل من قسم **Releases** هنا في GitHub (الشرح تحت).

---

## ⬇️ Download & install

### Option A — the installer (recommended)

1. Go to **[Releases](https://github.com/DodaPro/Halo/releases)** and
   download **`Halo-Setup-<version>.exe`** from the latest release.
2. Run it. Done — FFmpeg, Tesseract OCR and Pandoc are **bundled inside
   the installer**, so nothing is downloaded during installation and
   you do **not** need Python or git.

> **Windows SmartScreen note:** Halo is a free open-source app and is
> not code-signed yet, so Windows may show *"Windows protected your
> PC"*. Click **More info → Run anyway**. This is normal for unsigned
> indie software; the full source is right here to inspect.

Halo lives in the **system tray**: closing the window with **X** only
hides it (the drag shortcut keeps working). Quit fully from the tray
icon's **Exit** menu. You can also let Halo start with Windows
(Settings → *Start with Windows*).

### Option B — one-click setup script (no release needed)

Download the single file [`Halo-Setup.bat`](Halo-Setup.bat) and
double-click it. You pick a folder; the script downloads Halo from
GitHub as a ZIP (no git), installs Python 3.12 if it is missing,
installs the libraries and tools, creates a desktop shortcut and
starts Halo — every step automatic.

> Looking for a folder called **`app here`**? It is a signpost: GitHub
> repositories cannot store files over 100 MB and the installer is
> bigger than that, so the program itself lives on the
> [Releases](https://github.com/DodaPro/Halo/releases) page — GitHub's
> official download shelf, with version history.

---

## ✨ How it works

1. **Drag** any file in Explorer (or drop files into Halo's window).
2. **Hold the activation key** (default `Alt` — changeable in Settings
   to `Ctrl+Alt`, `Shift` or `Ctrl`). The wheel appears at your cursor,
   sized to fit the number of choices, in your light or dark theme.
3. **Drop on a format.** The wheel's hub always shows the format you
   are hovering in large type, so you know exactly where you are
   dropping even while the drag ghost covers the wheel.
4. The converted file lands next to the original (or in a fixed output
   folder — your choice in Settings), with a progress card and a tray
   notification when it finishes.

**Your originals are untouchable:** the drop target always forces a
*Copy* drop effect, so even `Shift`-dragging (Windows' "move") can
never delete or move your source file.

Prefer clicking? The main window converts too: drop files in, pick a
target format per file, press **Convert all** — jobs run in parallel
(light jobs are not stuck behind a long video encode).

## 🎨 Interface

- **Arabic and English** UI (full RTL support), switchable in Settings.
- **Light theme** (warm off-white, coral accent) and **dark theme**
  (graphite, sky-blue accent) — the radial wheel follows the theme.
- The wheel grows with the number of formats and every label stays
  readable; the hovered segment pops out smoothly while the hub names
  it in large type.

## 🔄 Supported conversions

Every conversion below is a real decode → encode through a proper
engine (FFmpeg, Pillow, PyMuPDF, Pandoc, Tesseract, fontTools).

| From | To |
|---|---|
| **Images** PNG · JPG · WebP · BMP · TIFF · GIF · ICO · HEIC · HEIF · AVIF | every other image format, PDF, SVG *(traced vector — best for logos & flat art)*, and text via **OCR** (Arabic + English) from PNG/JPG |
| **Video** MP4 · MKV · WebM · MOV · AVI · WMV · FLV · MPG · M4V · 3GP · TS | every other video format, animated GIF, and audio extraction to every audio format |
| **Audio** MP3 · WAV · FLAC · OGG · M4A · AAC · Opus · WMA · AIFF · AMR | every other audio format |
| **PDF** | Word (DOCX), Excel (XLSX), PowerPoint (PPTX), plain text |
| **Documents** MD · RTF · HTML · EPUB · TEX · ODT · DOCX · TXT | every other document format, PDF |
| **Spreadsheets** XLSX · CSV · ODS | every other spreadsheet format, PDF |
| **Subtitles** SRT · VTT · ASS | every other subtitle format |
| **Fonts** TTF · OTF · WOFF · WOFF2 | every other font format — with *real outline conversion* (glyf ↔ CFF), metrics preserved |

Notes:

- **Office files:** if Microsoft Office or LibreOffice is already
  installed on your PC, Halo can use it for extra fidelity. Halo never
  bundles or auto-downloads LibreOffice — if neither suite exists, the
  built-in engines still cover the spreadsheet/document conversions
  above, and Settings offers a manual LibreOffice download button.
- **Photos → SVG** is a *trace*: it suits logos and flat illustrations.
  A photograph becomes a flat, posterised approximation — Halo warns
  you when you try, and offers Fast / Balanced / High quality modes.

## 🔒 Privacy

Halo is **100% offline**. Your files never leave your computer — there
is no server, no upload, no analytics. The only network Halo ever
touches is an optional update check against GitHub Releases.

## 🛠️ Run from source / build

```bat
git clone https://github.com/DodaPro/Halo.git
cd Halo
run_halo.bat
```

`run_halo.bat` installs the Python requirements and downloads the
portable tools (FFmpeg, Tesseract, Pandoc) into `tools\` on first run.

**Build the installer** (maintainers): push a version tag and GitHub
Actions does the rest — tools download, PyInstaller onedir build,
Inno Setup packaging, and a published Release with
`Halo-Setup-<version>.exe` attached:

```bat
git tag v1.0.0
git push origin v1.0.0
```

## 📜 License & credits

Halo is released under the **GNU GPL v3** (it bundles the GPL build of
FFmpeg). Built with FFmpeg, Tesseract OCR, Pandoc, Pillow, PyMuPDF,
pdf2docx, vtracer and fontTools — thanks to their authors.
