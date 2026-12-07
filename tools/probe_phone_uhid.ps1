$ErrorActionPreference = 'Continue'
$adb = 'C:\Program Files\ADB\platform-tools\adb.exe'
$ser = '10.253.94.2:5555'
& $adb connect $ser 2>&1 | Out-Null

Write-Host "=== Phone UHID device state (before scrcpy) ===" -ForegroundColor Cyan
& $adb -s $ser shell 'ls -la /dev/hidraw* 2>/dev/null; echo ---; ls -la /dev/uinput 2>/dev/null; echo ---; cat /proc/modules 2>/dev/null | grep -iE "uhid|uinput|hci" ' 2>&1 | ForEach-Object { Write-Host "  $_" }

Write-Host "`n=== Can we write to a hidraw device from shell (root via Magisk)? ===" -ForegroundColor Cyan
& $adb -s $ser shell 'id; echo ---; which dd; echo ---; ls -la /dev/hidraw0 2>/dev/null' 2>&1 | ForEach-Object { Write-Host "  $_" }

Write-Host "`n=== scrcpy-server UHID: check the server binary for uhid injection ===" -ForegroundColor Cyan
& $adb -s $ser shell 'pm list packages 2>/dev/null | grep -i scrcpy' 2>&1 | ForEach-Object { Write-Host "  $_" }
Write-Host "(scrcpy-server is pushed on demand; UHID channel exists only while scrcpy runs)"
