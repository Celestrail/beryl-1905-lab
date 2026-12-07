# Final root-cause probe: USB power delivery / hub / RNDIS on connect
$ErrorActionPreference = 'SilentlyContinue'

Write-Host "=== USB xHCI controller power state (the host controller the phone/hub plug into) ===" -ForegroundColor Cyan
Get-CimInstance Win32_PnPSignedDriver | Where-Object { $_.DeviceName -match 'xHCI|SuperSpeed USB Hub|Generic SuperSpeed|USB Root Hub|USB Controller' } |
  Select-Object DeviceName, Status | Format-Table -AutoSize

Write-Host "=== USB power management policies (XHCI + hubs auto-suspend?) ===" -ForegroundColor Cyan
$usbPm = Get-CimInstance Win32_SystemDevice -ErrorAction SilentlyContinue | Where-Object { $_.Name -match 'xHCI|USB' }
$usbPm | ForEach-Object {
  $dev = $_.PSBase.Id
  try {
    $dev | ForEach-Object {
      $x = Get-CimInstance "root\cimv2:Win32_PnPEntity.DeviceID='$($_.PSBase.Id)'"
    }
  } catch {}
}
# Simpler: check the xHCI controller's power settings
Get-CimInstance Win32_PnPSignedDriver | Where-Object { $_.DeviceName -match 'xHCI' } | ForEach-Object {
  $devId = ($_.PNPDeviceID)
  Write-Host "xHCI PnPDeviceID not directly available via signed driver; using registry PM settings:" -ForegroundColor Yellow
}

Write-Host "=== Registry: USB selective suspend / xHCI allow-suspend (the classic phone-crash cause) ===" -ForegroundColor Cyan
$paths = @(
  'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{36fc9e60-4158-41a3-b2bb-c14fbb8a3c14}'
)
# xHCI GUID {36fc9e60-4158-41a3-b2bb-c14fbb8a3c14}
Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\Class' -ErrorAction SilentlyContinue | ForEach-Object {
  $cls = (Get-ItemProperty $_.PSPath).ClassGuid
  if ($cls -like '{36fc9e60*') {
    # this is USB controllers
    Get-ChildItem $_.PSPath | ForEach-Object {
      $p = $_.PSPath
      $allow = (Get-ItemProperty "$p" -ErrorAction SilentlyContinue).PSComputerName
      $v = Get-ItemProperty $p -ErrorAction SilentlyContinue
      if ($v.Keys -contains 'AllowIdleIrx') { Write-Host "  USB ctrl $($_.PSChildName): AllowIdleIrx=$($v.AllowIdleIrx)" }
      if ($v.Keys -contains 'EnhancedPowerManagement') { Write-Host "  USB ctrl $($_.PSChildName): EnhancedPowerManagement=$($v.EnhancedPowerManagement)" }
    }
  }
}

Write-Host "=== ADB devices (confirm link type: TCP 10.253.94.2 means Ethernet, not USB) ===" -ForegroundColor Cyan
adb devices -l 2>&1

Write-Host "=== Is the phone's USB data cable even plugged in (only Ethernet)? ===" -ForegroundColor Cyan
# If RNDIS / Android MTP / USB Storage is NOT in device list, the USB cable is likely UNPLUGGED (Ethernet only)
$usbPhone = Get-CimInstance Win32_PnPSignedDriver | Where-Object { $_.DeviceName -match 'Android USB|Samsung|Phone|MTP|Storage|RNDIS' }
if ($usbPhone) {
  Write-Host "USB-side phone device(s) ARE present => both USB + Ethernet wired:" -ForegroundColor Red
  $usbPhone | Select-Object DeviceName,Status | Format-Table -AutoSize
} else {
  Write-Host "No USB-side phone device enumerated => only Ethernet is wired (USB cable unplugged)." -ForegroundColor Green
  Write-Host "That means the 'crash on connect' is triggered by the Ethernet link coming up, not USB."
}
