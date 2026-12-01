# Halo — release packaging helper (Windows)
# The Tesseract installer ships language packs for 100+ languages.
# Halo's OCR uses Arabic + English only, so before the installer is
# built, drop every other traineddata file from tools\tesseract —
# this keeps well over a hundred megabytes out of Halo-Setup.exe.
# Run by the release workflow after tools/setup_tools.ps1.

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot          # Halo folder
$Data = Join-Path $Root "tools\tesseract\tessdata"
if (-not (Test-Path $Data)) {
    Write-Host "No bundled tessdata folder found, nothing to prune."
    exit 0
}
$removed = 0
Get-ChildItem $Data -Filter "*.traineddata" | ForEach-Object {
    if ($_.BaseName -notin @("ara", "eng")) {
        Remove-Item $_.FullName -Force
        $removed++
    }
}
Write-Host "Pruned $removed language packs; kept ara + eng."
