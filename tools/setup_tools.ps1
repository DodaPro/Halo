# Halo — portable tools setup (Windows)
# Downloads the external binaries Halo needs into the local tools\
# folder (portable: nothing is installed system-wide, PATH untouched):
#   * FFmpeg (GPL build, BtbN)            -> tools\ffmpeg\ffmpeg.exe
#   * Tesseract OCR (UB Mannheim build)   -> tools\tesseract\tesseract.exe
#     + ara/eng language data (tessdata_fast)
# Idempotent: anything already present is skipped. Run via setup.bat.

$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Root      = Split-Path -Parent $PSScriptRoot          # Halo folder
$ToolsDir  = Join-Path $Root "tools"
$Downloads = Join-Path $ToolsDir "downloads"
New-Item -ItemType Directory -Force -Path $Downloads | Out-Null

function Get-File($Url, $Out) {
    Write-Host "Downloading $Url"
    Invoke-WebRequest -Uri $Url -OutFile $Out -UseBasicParsing
}

# ---------------------------------------------------------------- FFmpeg
$FfmpegExe = Join-Path $ToolsDir "ffmpeg\ffmpeg.exe"
if (Test-Path $FfmpegExe) {
    Write-Host "FFmpeg: already present, skipping."
} else {
    $zip = Join-Path $Downloads "ffmpeg.zip"
    Get-File "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip" $zip
    $tmp = Join-Path $Downloads "ffmpeg-extract"
    if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
    Expand-Archive -Path $zip -DestinationPath $tmp -Force
    $found = Get-ChildItem $tmp -Recurse -Filter "ffmpeg.exe" | Select-Object -First 1
    if (-not $found) { throw "ffmpeg.exe not found inside the downloaded archive." }
    $destDir = Join-Path $ToolsDir "ffmpeg"
    New-Item -ItemType Directory -Force -Path $destDir | Out-Null
    # copy the whole bin folder content (ffmpeg.exe + any DLLs beside it)
    Copy-Item (Join-Path $found.Directory.FullName "*") $destDir -Force
    Remove-Item $tmp -Recurse -Force
    Write-Host "FFmpeg installed to tools\ffmpeg"
}

# ------------------------------------------------------------- Tesseract
$TessExe = Join-Path $ToolsDir "tesseract\tesseract.exe"
if (Test-Path $TessExe) {
    Write-Host "Tesseract: already present, skipping."
} else {
    # Resolve the latest UB Mannheim Windows installer from GitHub.
    $installerUrl = $null
    try {
        $rel = Invoke-RestMethod -Uri "https://api.github.com/repos/UB-Mannheim/tesseract/releases/latest" -UseBasicParsing
        $asset = $rel.assets | Where-Object { $_.name -like "tesseract-ocr-w64-setup-*.exe" } | Select-Object -First 1
        if ($asset) { $installerUrl = $asset.browser_download_url }
    } catch { Write-Host "GitHub API lookup failed, using pinned fallback." }
    if (-not $installerUrl) {
        $installerUrl = "https://github.com/UB-Mannheim/tesseract/releases/download/v5.4.0.20240606/tesseract-ocr-w64-setup-5.4.0.20240606.exe"
    }
    $installer = Join-Path $Downloads "tesseract-setup.exe"
    Get-File $installerUrl $installer

    # The installer is an NSIS archive: extract it with the standalone
    # 7-Zip extractor instead of installing system-wide.
    $sevenZr = Join-Path $Downloads "7zr.exe"
    if (-not (Test-Path $sevenZr)) { Get-File "https://www.7-zip.org/a/7zr.exe" $sevenZr }
    $tmp = Join-Path $Downloads "tesseract-extract"
    if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $tmp | Out-Null
    & $sevenZr x $installer "-o$tmp" -y | Out-Null
    $found = Get-ChildItem $tmp -Recurse -Filter "tesseract.exe" | Select-Object -First 1
    if (-not $found) { throw "tesseract.exe not found inside the extracted installer." }
    $destDir = Join-Path $ToolsDir "tesseract"
    New-Item -ItemType Directory -Force -Path $destDir | Out-Null
    Copy-Item (Join-Path $found.Directory.FullName "*") $destDir -Recurse -Force
    Remove-Item $tmp -Recurse -Force
    Write-Host "Tesseract installed to tools\tesseract"
}

# ------------------------------------------------- Tesseract lang data
$TessData = Join-Path $ToolsDir "tesseract\tessdata"
New-Item -ItemType Directory -Force -Path $TessData | Out-Null
foreach ($lang in @("ara", "eng")) {
    $file = Join-Path $TessData "$lang.traineddata"
    if (Test-Path $file) {
        Write-Host "tessdata ${lang}: already present, skipping."
    } else {
        Get-File "https://github.com/tesseract-ocr/tessdata_fast/raw/main/$lang.traineddata" $file
    }
}

Write-Host ""
Write-Host "Halo tools are ready:"
if (Test-Path $FfmpegExe) { & $FfmpegExe -version | Select-Object -First 1 }
if (Test-Path $TessExe)   { & $TessExe --version | Select-Object -First 1 }
