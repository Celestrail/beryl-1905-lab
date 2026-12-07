$ErrorActionPreference = 'Continue'
$scrcpy = 'C:\Users\__USER__\AppData\Local\Microsoft\WinGet\Packages\Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe\scrcpy-win64-v4.1\scrcpy.exe'
$adb    = 'C:\Program Files\ADB\platform-tools\adb.exe'

# 1) Confirm device is up over the dedicated Ethernet link.
& $adb connect '10.253.94.2:5555' 2>&1 | Out-Null
$st = & $adb -s '10.253.94.2:5555' get-state 2>&1
Write-Host "ADB state: $st"

# 2) Probe whether --otg works over a TCP/serial link.
#    OTG mode says "It may only work over USB", but it often works over
#    TCP too since it just needs the UHID kernel module on the device.
#    Launch with -s <serial>, --otg, --no-window, and let it run ~5s,
#    then check for the "UHID" / "otg" success lines in output.
Write-Host "`n=== Launching scrcpy --otg --no-window (5s probe) ==="
$out = '__NOVEL_DIR__\tools\otg_probe_out.txt'
$err = '__NOVEL_DIR__\tools\otg_probe_err.txt'
if (Test-Path $out) { Remove-Item $out }
if (Test-Path $err) { Remove-Item $err }

$p = Start-Process -FilePath $scrcpy `
    -ArgumentList @('-s','10.253.94.2:5555','--otg','--no-window','--no-audio','--keyboard=uhid','--mouse=uhid') `
    -RedirectStandardOutput $out -RedirectStandardError $err -PassThru -NoNewWindow

Start-Sleep -Seconds 5

$alive = -not $p.HasExited
Write-Host "scrcpy still alive after 5s: $alive"

Write-Host "`n=== stdout (first 30) ==="
Get-Content $out -ErrorAction SilentlyContinue | Select-Object -First 30 | ForEach-Object { Write-Host "  $_" }
Write-Host "`n=== stderr (first 30) ==="
Get-Content $err -ErrorAction SilentlyContinue | Select-Object -First 30 | ForEach-Object { Write-Host "  $_" }

# 3) Check if the UHID channel got created on the phone.
Write-Host "`n=== Phone UHID channel check ==="
& $adb -s '10.253.94.2:5555' shell 'ls /dev/hidraw* 2>/dev/null' 2>&1 | ForEach-Object { Write-Host "  $_" }

# 4) Clean up the probe instance.
if ($alive) {
    Write-Host "`nStopping probe scrcpy..."
    Stop-Process -Id $p.Id -Force
}
Write-Host "`nProbe complete."

