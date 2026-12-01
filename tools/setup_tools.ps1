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
$TessDir = Join-Path $ToolsDir "tesseract"
$TessExe = Join-Path $TessDir "tesseract.exe"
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
    if (-not (Test-Path $installer)) { Get-File $installerUrl $installer }
    New-Item -ItemType Directory -Force -Path $TessDir | Out-Null

    # Route 1 (primary): the vendor's NSIS installer in its supported
    # unattended mode — /S silent, /D = target folder (must stay the
    # last argument). This is the same silent mode package managers
    # use for this installer. Windows may show one UAC prompt.
    Write-Host "Installing Tesseract silently into tools\tesseract ..."
    try {
        Start-Process -FilePath $installer -ArgumentList "/S", "/D=$TessDir" -Wait
    } catch {
        Write-Host "Silent install could not start: $($_.Exception.Message)"
    }
    # An elevated NSIS installer can outlive its launcher process, so
    # wait a while for the binary to land before giving up on it.
    for ($i = 0; $i -lt 30 -and -not (Test-Path $TessExe); $i++) {
        Start-Sleep -Seconds 2
    }

    # Route 2 (fallback): extract the installer with the FULL 7-Zip.
    # The tiny 7zr.exe only understands .7z files and cannot open this
    # NSIS installer ("Cannot open the file as archive"); the full
    # 7z.exe opens it fine — verified against this exact installer
    # (139 files, tesseract.exe + DLLs at the extraction root). The
    # full 7-Zip is obtained from its official MSI through an
    # administrative (extraction-only, nothing installed) msiexec pass.
    if (-not (Test-Path $TessExe)) {
        Write-Host "Silent install produced no tesseract.exe; extracting with full 7-Zip instead ..."
        $msi = Join-Path $Downloads "7zip.msi"
        if (-not (Test-Path $msi)) { Get-File "https://www.7-zip.org/a/7z2501-x64.msi" $msi }
        $zdir = Join-Path $Downloads "7zip-admin"
        if (Test-Path $zdir) { Remove-Item $zdir -Recurse -Force }
        Start-Process msiexec.exe -ArgumentList "/a", "`"$msi`"", "TARGETDIR=`"$zdir`"", "/qn" -Wait
        $sevenZ = Get-ChildItem $zdir -Recurse -Filter "7z.exe" | Select-Object -First 1
        if ($sevenZ) {
            $tmp = Join-Path $Downloads "tesseract-extract"
            if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
            New-Item -ItemType Directory -Force -Path $tmp | Out-Null
            & $sevenZ.FullName x $installer "-o$tmp" -y | Out-Null
            $found = Get-ChildItem $tmp -Recurse -Filter "tesseract.exe" | Select-Object -First 1
            if ($found) {
                Copy-Item (Join-Path $found.Directory.FullName "*") $TessDir -Recurse -Force
            }
            Remove-Item $tmp -Recurse -Force
        }
    }
    if (-not (Test-Path $TessExe)) {
        throw "Tesseract setup failed: silent install and 7-Zip extraction both produced no tesseract.exe. Download $installerUrl manually, install it into $TessDir, then run setup.bat again."
    }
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

# ------------------------------------------------------------- Pandoc
$PandocDir = Join-Path $ToolsDir "pandoc"
$PandocExe = Join-Path $PandocDir "pandoc.exe"
if (Test-Path $PandocExe) {
    Write-Host "Pandoc: already present, skipping."
} else {
    $pandocVer = $null
    try {
        $rel = Invoke-RestMethod "https://api.github.com/repos/jgm/pandoc/releases/latest" -Headers @{ "User-Agent" = "Halo-Setup" }
        $pandocVer = $rel.tag_name
    } catch { $pandocVer = $null }
    if (-not $pandocVer) { $pandocVer = "3.8.3" }
    $zipUrl = "https://github.com/jgm/pandoc/releases/download/$pandocVer/pandoc-$pandocVer-windows-x86_64.zip"
    $zipPath = Join-Path $Downloads "pandoc.zip"
    Get-File $zipUrl $zipPath
    $tmp = Join-Path $Downloads "pandoc-x"
    if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
    Expand-Archive -Path $zipPath -DestinationPath $tmp -Force
    New-Item -ItemType Directory -Force -Path $PandocDir | Out-Null
    $found = Get-ChildItem $tmp -Recurse -Filter "pandoc.exe" | Select-Object -First 1
    if (-not $found) { throw "Pandoc download did not contain pandoc.exe." }
    Copy-Item $found.FullName $PandocExe -Force
    Remove-Item $tmp -Recurse -Force
    Write-Host "Pandoc installed to tools\pandoc"
}

Write-Host ""
Write-Host "Halo tools are ready:"
if (Test-Path $FfmpegExe) { & $FfmpegExe -version | Select-Object -First 1 }
if (Test-Path $TessExe)   { & $TessExe --version | Select-Object -First 1 }
if (Test-Path $PandocExe) { & $PandocExe --version | Select-Object -First 1 }
