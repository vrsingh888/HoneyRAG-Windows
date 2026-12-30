@echo off
cd /d "%~dp0"
if not exist ".venv\\Scripts\\python.exe" (
  echo Run setup_windows.bat first.
  pause
  exit /b 1
)
.venv\\Scripts\\python.exe -m unittest -v test_attacks.py test_core.py test_security.py test_multimodal.py test_vector_store.py
pause
