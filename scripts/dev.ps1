$ErrorActionPreference = 'Stop'

# Adds D:\sdks\python and D:\sdks\uv automatically if present
$uv = 'D:\sdks\uv\uv.exe'
$backendDir = Join-Path $PSScriptRoot '..\backend'
$venvPython = Join-Path $backendDir '.venv\Scripts\python.exe'

if (Test-Path $venvPython) {
  $env:MIS_PYTHON_PATH = $venvPython
  Write-Host "Using backend venv: $venvPython" -ForegroundColor Cyan
}

if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
  Write-Host "Node.js is not on PATH. Please install Node.js LTS (20+) before running the Electron UI." -ForegroundColor Yellow
  exit 1
}

npm run dev
