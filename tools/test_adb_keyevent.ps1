$ErrorActionPreference = 'Continue'
$adb = 'C:\Program Files\ADB\platform-tools\adb.exe'
$serial = '10.253.94.2:5555'

Write-Host "=== 1) Confirm ADB path works end-to-end (send KEYCODE_HOME) ==="
$cmd = & $adb -s $serial shell 'input keyevent 3; echo ADB_KEYEVENT_OK' 2>&1
Write-Host $cmd

Write-Host "`n=== 2) Confirm the phone can accept `input keyevent` (no error) ==="
$r = & $adb -s $serial shell 'input keyevent 3 2>&1; echo RC=$?' 2>&1
Write-Host $r

Write-Host "`n=== 3) Confirm the scrcpy UHID keyboard channel is present ==="
$uhid = & $adb -s $serial shell 'ls /dev/hidraw* 2>/dev/null; getprop ro.uhid.version 2>/dev/null; echo ---; dumpsys input 2>/dev/null | grep -i "uhid\|hid" | head -5' 2>&1
$uhid | ForEach-Object { Write-Host $_ }

Write-Host "`n=== 4) Check current ADB transport health ==="
& $adb -s $serial get-state 2>&1 | ForEach-Object { Write-Host $_ }
