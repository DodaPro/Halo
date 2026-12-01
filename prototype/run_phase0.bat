@echo off
REM Halo Phase 0 prototype launcher — installs PySide6 if missing, then runs.
python -c "import PySide6" 2>nul
if errorlevel 1 (
    echo Installing PySide6...
    python -m pip install PySide6
)
python "%~dp0halo_radial_prototype.py"
pause
