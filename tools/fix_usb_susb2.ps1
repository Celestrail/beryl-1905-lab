$ErrorActionPreference = 'SilentlyContinue'
$scheme = 'SCHEME_MIN'
$usbSub = '2a737441-1930-4402-8d77-b2bebba308a3'
$selSuspend = '48e6b7a6-50f5-4782-a5d4-53bb8f07e226'
$usb3Link = 'd4e98f31-5ffe-4ce1-be31-1b38b384c009'

Write-Host "=== Current USB power state ===" -ForegroundColor Cyan
powercfg /qh $scheme $usbSub | Select-String -Pattern 'USB|Current'

Write-Host "`n=== Set USB selective suspend = 0 (disabled) on active+AC+DC ===" -ForegroundColor Green
& powercfg /setacvalueindex $scheme $usbSub $selSuspend 0
& powercfg /setdcvalueindex $scheme $usbSub $selSuspend 0
& powercfg /setacvalueindex $scheme $usbSub $usb3Link 0
& powercfg /setactive $scheme

Write-Host "`n=== Verify ===" -ForegroundColor Cyan
powercfg /qh $scheme $usbSub | Select-String -Pattern 'USB|Current'
