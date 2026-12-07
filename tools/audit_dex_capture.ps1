$ErrorActionPreference = 'Continue'
$tools = '__NOVEL_DIR__\tools'
$codex = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Codex Tools"

Write-Host "=== Codex Tools shortcuts currently ===" -ForegroundColor Cyan
Get-ChildItem $codex -Filter '*.lnk' | ForEach-Object { Write-Host "  $($_.Name)" }

Write-Host "`n=== dex_capture.py syntax check ===" -ForegroundColor Cyan
python -c "import py_compile; py_compile.compile(r'$tools\dex_capture.py', doraise=True); print('SYNTAX OK')" 2>&1

Write-Host "`n=== Does a dex_capture process exist right now? ===" -ForegroundColor Cyan
Get-CimInstance Win32_Process -Filter "name='python.exe'" | Where-Object { $_.CommandLine -like '*dex_capture*' } | ForEach-Object { Write-Host "  PID $($_.ProcessId): $($_.CommandLine)" }
if (-not (Get-CimInstance Win32_Process -Filter "name='python.exe'" | Where-Object { $_.CommandLine -like '*dex_capture*' })) { Write-Host "  (none running)" }

Write-Host "`n=== scrcpy launcher shortcut-mod (the real input relay) ===" -ForegroundColor Cyan
Select-String -Path "$tools\start_scrcpy_dex_input.ps1" -Pattern 'shortcut-mod|keyboard=|mouse=' | ForEach-Object { Write-Host "  $($_.Line.Trim())" }

Write-Host "`n=== Any interposer error log from last run? ===" -ForegroundColor Cyan
$err = "$tools\cap_err.txt"
if (Test-Path $err) { Get-Content $err | Select-Object -Last 25 | ForEach-Object { Write-Host "  $_" } } else { Write-Host "  (no cap_err.txt)" }

