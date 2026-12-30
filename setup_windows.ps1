$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
Write-Host '=== HoneyRAG Windows-native setup ===' -ForegroundColor Cyan
if ([Environment]::Is64BitOperatingSystem -ne $true) { throw '64-bit Windows is required.' }
if ($env:PROCESSOR_ARCHITECTURE -notmatch 'AMD64') { Write-Warning 'This package targets Windows x64. Confirm this is an x64 Python installation.' }

$py = Get-Command py -ErrorAction SilentlyContinue
if (-not $py) { throw 'Python Launcher not found. Install Python 3.11 x64 from https://www.python.org/downloads/windows/ and enable the Python Launcher.' }
& py -3.11 --version
if ($LASTEXITCODE -ne 0) { throw 'Python 3.11 was not found. Install Python 3.11 x64, then rerun this script.' }
$pythonBits = & py -3.11 -c "import struct; print(struct.calcsize('P') * 8)"
if ($pythonBits.Trim() -ne '64') { throw 'Python 3.11 x64 is required. The selected Python interpreter is not 64-bit.' }

if (-not (Test-Path '.venv')) { & py -3.11 -m venv .venv }
$venvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $venvPython -m pip install --upgrade pip wheel setuptools
if ($LASTEXITCODE -ne 0) { throw 'pip bootstrap failed.' }

Write-Host 'Installing CPU-only PyTorch. The NVIDIA GPU is reserved for Ollama generation.' -ForegroundColor Yellow
& $venvPython -m pip install torch --index-url https://download.pytorch.org/whl/cpu
if ($LASTEXITCODE -ne 0) { throw 'CPU PyTorch installation failed.' }
& $venvPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }

if (-not (Test-Path '.env')) {
    Copy-Item '.env.example' '.env'
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $randomBytes = New-Object byte[] 32
    $rng.GetBytes($randomBytes)
    $rng.Dispose()
    $pw = [BitConverter]::ToString($randomBytes).Replace('-', '').ToLowerInvariant()
    $envContents = Get-Content '.env' -Raw
    $envContents = [regex]::Replace($envContents, '(?m)^DASHBOARD_PASSWORD=.*$', "DASHBOARD_PASSWORD=$pw")
    $utf8NoBom = New-Object System.Text.UTF8Encoding -ArgumentList $false
    [System.IO.File]::WriteAllText((Join-Path $PSScriptRoot '.env'), $envContents, $utf8NoBom)
}
New-Item -ItemType Directory -Force -Path 'data\documents','data\quarantine','logs' | Out-Null

$ollama = Get-Command ollama -ErrorAction SilentlyContinue
if ($ollama) {
    Write-Host 'Ollama detected. Pulling compact 1.5B Q4_K_M model (about 986 MB).' -ForegroundColor Cyan
    & ollama pull qwen2.5:1.5b-instruct-q4_K_M
    if ($LASTEXITCODE -ne 0) { Write-Warning 'Model pull failed. Run: ollama pull qwen2.5:1.5b-instruct-q4_K_M' }
} else {
    Write-Warning 'Ollama is not installed. Install it from https://ollama.com/download/windows, then run: ollama pull qwen2.5:1.5b-instruct-q4_K_M'
}

Write-Host ''
Write-Host 'Setup completed. Next: run preload_models.bat, then start_honeyrag.bat.' -ForegroundColor Green
