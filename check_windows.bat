@echo off
cd /d "%~dp0"
echo ==== OS / Python ====
ver
py -3.11 --version
echo.
echo ==== NVIDIA GPU / VRAM ====
where nvidia-smi >nul 2>nul
if errorlevel 1 (echo nvidia-smi not found. Install/update the NVIDIA driver.) else (nvidia-smi)
echo.
echo ==== Ollama / model ====
where ollama >nul 2>nul
if errorlevel 1 (echo Ollama not installed.) else (ollama list)
echo.
echo ==== Local service ====
curl -s http://127.0.0.1:11434/api/tags
echo.
pause
