$ErrorActionPreference = 'Stop'
$py   = '__NOVEL_DIR__\tools\dex_capture.py'
$logfile = '__NOVEL_DIR__\tools\dex_capture.log'
$adb  = 'C:\Program Files\ADB\platform-tools\adb.exe'
$ser  = '10.253.94.2:5555'

& $adb -s $ser get-state | Out-Null
if (Test-Path -LiteralPath $logfile) { Remove-Item -LiteralPath $logfile -Force }

$interposer = Start-Process -FilePath 'python' -ArgumentList "`"$py`"" `
    -RedirectStandardOutput "__NOVEL_DIR__\tools\cap_out.txt" `
    -RedirectStandardError  "__NOVEL_DIR__\tools\cap_err.txt" `
    -PassThru -NoNewWindow
Start-Sleep -Seconds 3

# Use `keyboard` lib (the same lib the hook uses) so it *is* seen.
$sim = @"
import keyboard, time
time.sleep(0.5)
keyboard.press('f1'); keyboard.release('f1')   # toggle ON
time.sleep(1.0)
keyboard.press('h'); keyboard.release('h'); time.sleep(0.5)
keyboard.press('i'); keyboard.release('i'); time.sleep(0.5)
keyboard.press('e'); keyboard.release('e'); time.sleep(0.5)
time.sleep(0.5)
keyboard.press('f1'); keyboard.release('f1')   # toggle OFF
time.sleep(0.5)
"@
$simFile = '__NOVEL_DIR__\tools\_sim.py'
Set-Content -LiteralPath $simFile -Value $sim
python $simFile

Start-Sleep -Seconds 2

Write-Host "=== Shared log file ===" -ForegroundColor Cyan
if (Test-Path -LiteralPath $logfile) { Get-Content -LiteralPath $logfile } else { Write-Host "(no log)" }

Stop-Process -Id $interposer.Id -Force -ErrorAction SilentlyContinue
Remove-Item $simFile -ErrorAction SilentlyContinue
Write-Host "`nDone. Expect: TOGGLE ON, swallowed+forwarded h/i/e, TOGGLE OFF." -ForegroundColor Yellow

