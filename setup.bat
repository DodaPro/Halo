@echo off
REM Halo — one-time portable tools setup: downloads FFmpeg + Tesseract
REM into the local tools\ folder. Nothing is installed system-wide.
cd /d %~dp0
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\setup_tools.ps1"
if errorlevel 1 (
    echo.
    echo Setup did not finish. Check your internet connection and run setup.bat again.
)
pause
