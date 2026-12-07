$ErrorActionPreference = 'Continue'
$scrcpy = 'C:\Users\__USER__\AppData\Local\Microsoft\WinGet\Packages\Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe\scrcpy-win64-v4.1\scrcpy.exe'
$adb    = 'C:\Program Files\ADB\platform-tools\adb.exe'
& $adb connect '10.253.94.2:5555' 2>&1 | Out-Null

# Does --no-window + --keyboard=uhid still send keys?
# Launch with a visible-but-hidden approach is not possible via flags alone;
# scrcpy with --no-window has NO window, so it can't take keyboard focus.
# Therefore keyboard input REQUIRES a window. Probe: does scrcpy start a
# tiny hidden window that SDL still treats as the input target?
Write-Host "=== Probe: scrcpy with a 1px offscreen window + UHID (6s) ==="
$out = '__NOVEL_DIR__\tools\focus_probe_out.txt'
$err = '__NOVEL_DIR__\tools\focus_probe_err.txt'
if (Test-Path $out) { Remove-Item $out }
if (Test-Path $err) { Remove-Item $err }

# Use a tiny off-screen window so the relay stays alive AND SDL has an
# input target. --window-x/y place it offscreen; --window-width=2 small.
$p = Start-Process -FilePath $scrcpy `
    -ArgumentList @('-s','10.253.94.2:5555','--no-video','--no-audio',
                    '--keyboard=uhid','--mouse=uhid','--shortcut-mod=lctrl',
                    '--kill-adb-on-close','--always-on-top',
                    '--window-x=5000','--window-y=5000') `
    -RedirectStandardOutput $out -RedirectStandardError $err -PassThru -NoNewWindow

Start-Sleep -Seconds 6
$alive = -not $p.HasExited
Write-Host "scrcpy alive after 6s: $alive"

Write-Host "`n=== stdout ==="
Get-Content $out -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "  $_" }
Write-Host "`n=== stderr ==="
Get-Content $err -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "  $_" }

# Confirm the scrcpy process has a window we can focus.
$win = Get-CimInstance Win32_Process -Filter "Name='scrcpy.exe'" | Where-Object { $_.ProcessId -eq $p.Id }
Write-Host "`nscrcpy process: PID $($p.Id) alive=$alive"

if ($alive) {
    Write-Host "`nStopping probe..."
    Stop-Process -Id $p.Id -Force
}
Write-Host "Probe complete. If it stayed alive with an offscreen window, we can keep a hidden window that holds focus."

