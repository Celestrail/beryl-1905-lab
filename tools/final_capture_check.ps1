$ErrorActionPreference = 'Stop'
Write-Host "=== psutil check ==="
python -c "import psutil; print('psutil', psutil.__version__)" 2>&1

Write-Host "`n=== Final syntax + stop-block check ==="
python -c "import ast; ast.parse(open(r'__NOVEL_DIR__\tools\dex_capture.py').read()); print('PY SYNTAX OK')"

Write-Host "`n=== Confirm scrcpy relay + ADB are live ==="
& 'C:\Program Files\ADB\platform-tools\adb.exe' -s 10.253.94.2:5555 get-state 2>&1 | ForEach-Object { Write-Host "ADB state: $_" }
Get-Process scrcpy -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "scrcpy running: PID $($_.Id)" }
if (-not (Get-Process scrcpy -ErrorAction SilentlyContinue)) { Write-Host "scrcpy NOT running (start it from Codex Tools: DeX Scrcpy Start)" }

