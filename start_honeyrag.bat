@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Missing virtual environment. Run setup_windows.bat first.
  pause
  exit /b 1
)
.venv\Scripts\python.exe run_vesper.py
pause
