$ErrorActionPreference = 'Continue'
$toolsDir = '__NOVEL_DIR__\tools'
$launcher = Join-Path $toolsDir 'start_scrcpy_dex_input.ps1'
& powershell -NoProfile -ExecutionPolicy Bypass -File $launcher -Stop | Out-Null
Start-Sleep -Milliseconds 500
Write-Host "=== Remaining scrcpy / F1 relay processes ==="
$sc = @(Get-CimInstance Win32_Process -Filter "Name='scrcpy.exe'" -ErrorAction SilentlyContinue |
       Where-Object { $_.CommandLine -match '--no-video' })
$py = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
       Where-Object { $_.CommandLine -match 'dex_' })
if ($sc) { $sc | ForEach-Object { Write-Host "  scrcpy PID $($_.ProcessId)" } } else { Write-Host "  (no scrcpy)" }
if ($py) { $py | ForEach-Object { Write-Host "  py     PID $($_.ProcessId)" } } else { Write-Host "  (no dex python)" }

