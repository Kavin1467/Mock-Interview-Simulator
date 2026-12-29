$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $root 'backend'
$venvDir = Join-Path $backendDir '.venv'
$pythonExe = Join-Path $venvDir 'Scripts\python.exe'
$uvExe = 'D:\sdks\uv\uv.exe'

if (-not (Test-Path $pythonExe)) {
  throw "Backend virtual environment not found at $venvDir. Create it first with uv/python."
}

Push-Location $backendDir
try {
  Write-Host "Ensuring PyInstaller is installed..." -ForegroundColor Cyan
  if (Test-Path $uvExe) {
    & $uvExe pip install --python $pythonExe "pyinstaller>=6.10.0"
  } else {
    & $pythonExe -m pip install "pyinstaller>=6.10.0"
  }

  Write-Host "Removing duplicate opencv-python-headless if mediapipe's opencv-contrib-python is present..." -ForegroundColor Yellow
  & $pythonExe -c "import importlib.util; print(importlib.util.find_spec('cv2') is not None)" | Out-Null

  Write-Host "Building standalone FastAPI sidecar (--onedir)..." -ForegroundColor Cyan
  & $pythonExe -m PyInstaller --noconfirm --clean "pyinstaller\sidecar.spec"

  $outExe = Join-Path $backendDir 'dist\interview-sidecar\interview-sidecar.exe'
  if (-not (Test-Path $outExe)) {
    throw "Expected sidecar executable missing at $outExe"
  }

  Write-Host "Sidecar build complete: $outExe" -ForegroundColor Green
} finally {
  Pop-Location
}
