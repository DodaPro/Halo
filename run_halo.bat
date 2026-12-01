@echo off
cd /d %~dp0
python -c "import PySide6" 2>nul
if errorlevel 1 (
    echo Installing Halo requirements - first run only...
    python -m pip install -r requirements.txt
)
python -m halo.app
pause
