$ErrorActionPreference = 'Continue'
$toolsDir = '__NOVEL_DIR__\tools'

Write-Host "=== Running scrcpy / dex processes ===" -ForegroundColor Cyan
$sc = @(Get-CimInstance Win32_Process -Filter "Name='scrcpy.exe'" -ErrorAction SilentlyContinue)
if ($sc) { $sc | ForEach-Object { Write-Host "  scrcpy PID $($_.ProcessId)" } } else { Write-Host "  (no scrcpy running)" }
$py = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -match 'dex_' })
if ($py) { $py | ForEach-Object { Write-Host "  py PID $($_.ProcessId): $($_.CommandLine)" } } else { Write-Host "  (no dex python running)" }

Write-Host "`n=== Is scrcpy's UHID keyboard actually a global capture? ===" -ForegroundColor Cyan
Write-Host "Read the scrcpy docs claim: UHID simulates a physical HID keyboard"
Write-Host "on the phone. The QUESTION is whether it grabs PC keys only when its"
Write-Host "SDL window has focus (global) or only when that window is foreground."

# Empirically test: launch scrcpy with UHID keyboard+mouse, then check if it
# can receive keys while ANOTHER window has focus.
$scrcpy = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages\Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe\scrcpy-win64-v4.1\scrcpy.exe'
$adb = 'C:\Program Files\ADB\platform-tools\adb.exe'
& $adb connect '10.253.94.2:5555' 2>&1 | Out-Null
Write-Host "`nADB state: $(& $adb -s 10.253.94.2:5555 get-state 2>&1)"

