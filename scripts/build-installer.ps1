$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot

if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
  throw "Node.js LTS (20+) is required to build the React UI and Electron NSIS .exe installer."
}

Push-Location $root
try {
  if (-not (Test-Path 'node_modules')) {
    Write-Host "Installing npm dependencies..." -ForegroundColor Cyan
    npm install
  }

  Write-Host "1/3 Building Python AI sidecar..." -ForegroundColor Cyan
  & (Join-Path $PSScriptRoot 'build-sidecar.ps1')

  Write-Host "2/3 Building React UI and Electron main process..." -ForegroundColor Cyan
  npm run build

  Write-Host "3/3 Packaging Windows NSIS .exe installer..." -ForegroundColor Cyan
  npx electron-builder --win nsis

  Write-Host "Installer complete! Check the release/ folder." -ForegroundColor Green
} finally {
  Pop-Location
}
