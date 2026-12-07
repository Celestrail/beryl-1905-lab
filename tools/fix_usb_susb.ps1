# Disarm the classic phone-connect freeze: stop xHCI auto-suspend
$ErrorActionPreference = 'Continue'

Write-Host "=== Before ===" -ForegroundColor Cyan
powercfg /q SCHEME_ACTIVE SUB_USB 2>$null | Select-String -Pattern 'SUB_USB|GUID|Current'

# xHCI selective-suspend: 0 = never allow the USB hub to auto-suspend
# Set the "USB selective suspend" policy to Disabled on the active scheme
powercfg /setacvalueindex SCHEME_ACTIVE SUB_USB SUB_USB_SELECTIVE 0
powercfg /setdcvalueindex SCHEME_ACTIVE SUB_USB SUB_USB_SELECTIVE 0
powercfg /setactive SCHEME_ACTIVE

# Also make sure USB2/USB3 power-saving off for the controllers
Write-Host "`n=== Disable 'USB selective suspend' + verify ===" -ForegroundColor Green
powercfg /q SCHEME_ACTIVE SUB_USB | Select-String -Pattern 'GUID.*SUB|Power Settings|Current.*GUID'

Write-Host "`nAlso: in Device Manager, for each 'USB xHCI Controller' and 'Generic SuperSpeed USB Hub', Properties > Power Management > UNCHECK 'Allow the computer to turn off this device to save power'." -ForegroundColor Yellow
Write-Host "This last step is per-device in GUI and is the one that usually fixes the hard-freeze."
