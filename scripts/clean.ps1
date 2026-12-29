$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$targets = @(
  'dist',
  'dist-electron',
  'release',
  'backend\build',
  'backend\dist'
)

foreach ($t in $targets) {
  $full = Join-Path $root $t
  if (Test-Path $full) {
    Write-Host "Removing $full" -ForegroundColor Yellow
    Remove-Item -Recurse -Force $full
  }
}

Write-Host "Clean complete." -ForegroundColor Green
