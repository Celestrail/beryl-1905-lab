$ErrorActionPreference = 'Continue'
$toolsDir = '__NOVEL_DIR__\tools'
$adb = 'C:\Program Files\ADB\platform-tools\adb.exe'
$scrcpy = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages\Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe\scrcpy-win64-v4.1\scrcpy.exe'

& $adb connect '10.253.94.2:5555' 2>&1 | Out-Null
Write-Host "ADB state: $(& $adb -s '10.253.94.2:5555' get-state 2>&1)"

# Probe: scrcpy UHID keyboard — does it require window focus, or is it global?
# We launch scrcpy, then send an ADB keyevent to prove the UHID channel is up.
Write-Host "`n=== Launching scrcpy UHID (6s probe) ==="
$out = "$toolsDir\probe_uhid_out.txt"
$err = "$toolsDir\probe_uhid_err.txt"
if (Test-Path $out) { Remove-Item $out }
if (Test-Path $err) { Remove-Item $err }

$p = Start-Process -FilePath $scrcpy `
    -ArgumentList @('-s','10.253.94.2:5555','--no-video','--no-audio',
                    '--keyboard=uhid','--mouse=uhid','--shortcut-mod=lctrl',
                    '--kill-adb-on-close') `
    -RedirectStandardOutput $out -RedirectStandardError $err -PassThru -NoNewWindow
Start-Sleep -Seconds 6

$alive = -not $p.HasExited
Write-Host "scrcpy alive after 6s: $alive"
Write-Host "`n--- stdout ---"
Get-Content $out -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "  $_" }
Write-Host "`n--- stderr ---"
Get-Content $err -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "  $_" }

# Confirm the phone's UHID channel is alive.
Write-Host "`n=== Phone UHID channels ==="
& $adb -s '10.253.94.2:5555' shell 'ls /dev/hidraw* 2>/dev/null; echo ---; dmesg 2>/dev/null | grep -i uhid | tail -5' 2>&1 | ForEach-Object { Write-Host "  $_" }

if ($alive) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue; Write-Host "`nStopped probe scrcpy." }

