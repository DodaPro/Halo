@echo off
cd /d %~dp0
REM Always sync Python requirements (fast when already satisfied) —
REM a git pull that adds new packages must never leave Halo broken.
python -m pip install -q -r requirements.txt
REM Portable tools: if FFmpeg/Tesseract are neither in tools\ nor on
REM PATH, run the one-time downloader automatically.
if exist tools\ffmpeg\ffmpeg.exe goto tools_ok
where ffmpeg >nul 2>nul
if errorlevel 1 goto need_setup
if exist tools\tesseract\tesseract.exe goto tess_ok
where tesseract >nul 2>nul
if errorlevel 1 goto need_setup
:tess_ok
if exist tools\pandoc\pandoc.exe goto tools_ok
where pandoc >nul 2>nul
if errorlevel 1 goto need_setup
goto tools_ok
:need_setup
echo First run: downloading FFmpeg and Tesseract into the tools folder...
call setup.bat
:tools_ok
python -m halo.app
pause
