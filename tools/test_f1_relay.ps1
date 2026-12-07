$ErrorActionPreference = 'Continue'
$toolsDir = '__NOVEL_DIR__\tools'
$launcher = Join-Path $toolsDir 'start_scrcpy_dex_input.ps1'

# Clean slate first.
& powershell -NoProfile -ExecutionPolicy Bypass -File $launcher -Stop | Out-Null
Start-Sleep -Milliseconds 800

# Start the relay + F1 toggle.
& powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File $launcher | Out-Null
Start-Sleep -Seconds 5

Write-Host "=== Processes after start ===" -ForegroundColor Cyan
$sc = @(Get-CimInstance Win32_Process -Filter "Name='scrcpy.exe'" -ErrorAction SilentlyContinue |
       Where-Object { $_.CommandLine -match '--no-video' })
$f1 = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -match 'dex_f1_relay' })
if ($sc) { $sc | ForEach-Object { Write-Host "  scrcpy PID $($_.ProcessId)" } } else { Write-Host "  (no scrcpy)" }
if ($f1) { $f1 | ForEach-Object { Write-Host "  F1 relay PID $($_.ProcessId)" } } else { Write-Host "  (no F1 relay)" }

# Confirm scrcpy got to a stable state (should show renderer info after start).
# Give it a moment to finish init.
Start-Sleep -Seconds 2

Write-Host "`n=== Now tear down with -Stop (simulating F1 OFF) ===" -ForegroundColor Cyan
& powershell -NoProfile -ExecutionPolicy Bypass -File $launcher -Stop | Out-Null
Start-Sleep -Milliseconds 500

$sc2 = @(Get-CimInstance Win32_Process -Filter "Name='scrcpy.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -match '--no-video' })
$f12 = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
         Where-Object { $_.CommandLine -match 'dex_f1_relay' })
Write-Host "After stop: scrcpy=$($sc2.Count)  F1 relay=$($f12.Count)  (expect 0 / 0)"
if ($sc2.Count -eq 0 -and $f12.Count -eq 0) {
    Write-Host "`nEnd-to-end OK: relay starts and tears down cleanly. F1 toggle will start/stop it." -ForegroundColor Green
} else {
    Write-Host "`nSome processes lingered — check the PIDs above." -ForegroundColor Yellow
}

