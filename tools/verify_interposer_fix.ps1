$ErrorActionPreference = 'Continue'
$py  = '__NOVEL_DIR__\tools\dex_capture.py'
$out = '__NOVEL_DIR__\tools\cap_out.txt'
$err = '__NOVEL_DIR__\tools\cap_err.txt'
$log = '__NOVEL_DIR__\tools\dex_capture.log'

# 1) Syntax check
python -c "import py_compile; py_compile.compile(r'$py', doraise=True); print('SYNTAX OK')"

# 2) Stop any running interposer + clear logs
python $py -stop 2>&1 | Out-Null
Start-Sleep -Milliseconds 400
if (Test-Path $out) { Remove-Item $out }
if (Test-Path $err) { Remove-Item $err }
if (Test-Path $log) { Remove-Item $log }

# 3) Start it and check it survives 6s
$p = Start-Process -FilePath 'python' -ArgumentList "`"$py`"" `
    -RedirectStandardOutput $out -RedirectStandardError $err `
    -PassThru -NoNewWindow
Start-Sleep -Seconds 6

Write-Host "=== Survive 6s? ===" -ForegroundColor Cyan
if ($p.HasExited) {
    Write-Host "EXITED (code '$($p.ExitCode)'). Still crashing." -ForegroundColor Red
    Get-Content $err -ErrorAction SilentlyContinue | Select-Object -Last 20 | ForEach-Object { Write-Host "  ERR $_" }
    exit 1
} else {
    Write-Host "STILL RUNNING (PID $($p.Id)). Crash fixed." -ForegroundColor Green
}

# 4) Let the heartbeat log a couple of cycles
Start-Sleep -Seconds 4

Write-Host "`n=== Interposer event log (shared file) ===" -ForegroundColor Cyan
if (Test-Path $log) { Get-Content $log } else { Write-Host "(no log yet)" }

# 5) Confirm the ADB relay channel is still healthy (the thing keys get forwarded to)
$adb = 'C:\Program Files\ADB\platform-tools\adb.exe'
$ser = '10.253.94.2:5555'
& $adb -s $ser get-state | ForEach-Object { Write-Host "ADB state: $_" }
$r = & $adb -s $ser shell 'input keyevent 3' 2>&1
Write-Host "ADB keyevent test rc=$LASTEXITCODE $r"

# 6) Leave it running so you can test F1 live.
Write-Host "`nInterposer left RUNNING (PID $($p.Id))." -ForegroundColor Yellow
Write-Host "Now test on your PC: press F1 -> CAPTURE ON. Type a few keys (they should hit the phone, not Windows). Press F1 again -> CAPTURE OFF." -ForegroundColor Yellow
Write-Host "Quit it with 'DeX Capture Stop' from the Start Menu when done." -ForegroundColor Yellow

