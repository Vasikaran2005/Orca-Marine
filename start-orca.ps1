Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$distIndex = Get-Item .\dist\index.html -ErrorAction SilentlyContinue
$latestSource = Get-ChildItem .\src, .\index.html, .\vite.config.js -Recurse -File |
  Sort-Object LastWriteTimeUtc -Descending |
  Select-Object -First 1

if (-not $distIndex -or $latestSource.LastWriteTimeUtc -gt $distIndex.LastWriteTimeUtc) {
  npm.cmd run build
}

Start-Process -WindowStyle Hidden -FilePath python -ArgumentList 'server.py' -WorkingDirectory $root
Start-Sleep -Seconds 3
Write-Host 'ORCA is ready at http://127.0.0.1:5001'
