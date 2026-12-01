@echo off
REM ============================================================
REM  Halo - One-Click Setup (temporary alternative installer)
REM
REM  Download ONLY this file, double-click it, and everything
REM  happens on its own:
REM    1. you pick the install folder (default: %USERPROFILE%\Halo)
REM    2. Halo is downloaded from GitHub as a ZIP (no git needed)
REM    3. Python 3.12 is installed if it is missing
REM    4. Halo's libraries and tools (FFmpeg, Tesseract, Pandoc)
REM       are downloaded and set up
REM    5. a desktop shortcut is created and Halo starts
REM  Nothing is installed system-wide except Python (per-user),
REM  and only when it was missing.
REM ============================================================
setlocal EnableExtensions
title Halo - One-Click Setup

echo.
echo   Halo - One-Click Setup
echo   ----------------------
echo   Sit back: download, setup and start are all automatic.
echo.

REM ---------------- 1) choose the install folder ----------------
set "DEST="
for /f "delims=" %%F in ('powershell -NoProfile -STA -ExecutionPolicy Bypass -Command "Add-Type -AssemblyName System.Windows.Forms; $d = New-Object System.Windows.Forms.FolderBrowserDialog; $d.Description = 'Choose where to install Halo'; $d.SelectedPath = $env:USERPROFILE; if ($d.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { [Console]::Out.Write($d.SelectedPath) }"') do set "DEST=%%F"
if not defined DEST set "DEST=%USERPROFILE%\Halo"
for %%I in ("%DEST%") do if /i not "%%~nxI"=="Halo" set "DEST=%DEST%\Halo"
echo   Install folder: %DEST%
if not exist "%DEST%" mkdir "%DEST%"

REM ---------------- 2) download Halo (ZIP, no git) --------------
set "ZIP=%TEMP%\halo-main.zip"
set "EXT=%TEMP%\halo-extract"
echo   Downloading Halo from GitHub...
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://github.com/DodaPro/Halo/archive/refs/heads/main.zip' -OutFile '%ZIP%' -UseBasicParsing"
if errorlevel 1 goto :fail_download
if exist "%EXT%" rmdir /s /q "%EXT%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -Path '%ZIP%' -DestinationPath '%EXT%' -Force"
if errorlevel 1 goto :fail_download
xcopy "%EXT%\Halo-main\*" "%DEST%\" /E /Y /Q >nul
if errorlevel 1 goto :fail_download
echo   Halo downloaded.

REM ---------------- 3) make sure Python exists ------------------
set "PYEXE="
set "PYARGS="
py -3 -c "import sys" >nul 2>nul
if not errorlevel 1 (
    set "PYEXE=py"
    set "PYARGS=-3"
    goto :have_python
)
python -c "import sys" >nul 2>nul
if not errorlevel 1 (
    set "PYEXE=python"
    goto :have_python
)
echo   Python was not found - installing Python 3.12 for this user...
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe' -OutFile '%TEMP%\python-setup.exe' -UseBasicParsing"
if errorlevel 1 goto :fail_python
"%TEMP%\python-setup.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_pip=1 Include_launcher=1
set "PYEXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PYEXE%" (
    set "PYEXE=py"
    set "PYARGS=-3"
)
:have_python
echo   Python ready.

REM ---------------- 4) libraries + tools ------------------------
cd /d "%DEST%"
echo   Installing Halo's libraries (one time)...
"%PYEXE%" %PYARGS% -m pip install -q -r requirements.txt
if errorlevel 1 goto :fail_deps
echo   Downloading FFmpeg, Tesseract and Pandoc (one time)...
powershell -NoProfile -ExecutionPolicy Bypass -File "%DEST%\tools\setup_tools.ps1"
if errorlevel 1 goto :fail_tools

REM ---------------- 5) desktop shortcut + start ------------------
powershell -NoProfile -ExecutionPolicy Bypass -Command "$w = New-Object -ComObject WScript.Shell; $s = $w.CreateShortcut([IO.Path]::Combine([Environment]::GetFolderPath('Desktop'), 'Halo.lnk')); $s.TargetPath = '%DEST%\run_halo.bat'; $s.WorkingDirectory = '%DEST%'; if (Test-Path '%DEST%\assets\halo.ico') { $s.IconLocation = '%DEST%\assets\halo.ico' }; $s.Save()"
set "PYWEXE=%PYEXE%"
if /i "%PYEXE%"=="py" set "PYWEXE=pyw"
if exist "%PYEXE%" set "PYWEXE=%PYEXE:python.exe=pythonw.exe%"
echo.
echo   Done! Halo is installed in %DEST%
echo   Starting Halo now - look for its icon near the clock.
start "" /D "%DEST%" "%PYWEXE%" %PYARGS% -m halo.app
echo.
pause
exit /b 0

:fail_download
echo.
echo   ERROR: the Halo download failed. Check your internet
echo   connection and run this file again.
goto :end_fail
:fail_python
echo.
echo   ERROR: the Python download failed. Check your internet
echo   connection and run this file again.
goto :end_fail
:fail_deps
echo.
echo   ERROR: installing Halo's libraries failed. Run this
echo   file again; finished steps are kept.
goto :end_fail
:fail_tools
echo.
echo   ERROR: downloading the tools (FFmpeg/Tesseract/Pandoc)
echo   failed. Run this file again; finished steps are kept.
:end_fail
echo.
pause
exit /b 1
