$ErrorActionPreference = 'SilentlyContinue'

Write-Host "=== 1. Is the phone physically connected RIGHT NOW? ===" -ForegroundColor Cyan
$p = Get-CimInstance Win32_PnPSignedDriver | Where-Object { $_.DeviceName -match 'Android|Samsung|Phone' -and $_.Status -ne 'OK' }
$all = Get-CimInstance Win32_PnPSignedDriver | Where-Object { $_.DeviceName -match 'Android|Samsung|Phone' }
Write-Host "Phone devices found: $($all.Count)"
$all | Select-Object DeviceName, Status, DriverVersion | Format-Table -AutoSize

Write-Host "=== 2. USB hub / adapter in use (the 'Vention' hub) ===" -ForegroundColor Cyan
Get-CimInstance Win32_PnPSignedDriver | Where-Object { $_.DeviceName -match 'USB|Hub|Vention|RNDIS' } |
  Select-Object DeviceName, Status, DriverVersion | Format-Table -AutoSize

Write-Host "=== 3. ADB / scrcpy / samsung services that auto-start on phone connect ===" -ForegroundColor Cyan
# Look at startup / scheduled tasks that fire on the phone
Get-ScheduledTask -ErrorAction SilentlyContinue |
  Where-Object { $_.TaskName -match 'adb|smb|samba|scrcpy|dex|qidian|samsung' -or $_.Actions.Execute -match 'adb|smb|samba|scrcpy' } |
  Select-Object TaskName, State, @{n='Exec';e={$_.Actions.Execute}} | Format-Table -Wrap 160

Write-Host "=== 4. Startup folder + Run keys that mention the phone stack ===" -ForegroundColor Cyan
$run = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run','HKLM:\Software\Microsoft\Windows\CurrentVersion\Run'
foreach ($k in $run) {
  if (Test-Path $k) {
    Get-ItemProperty $k | Get-Member -MemberType NoteProperty | Where-Object { $_.Name -match 'adb|smb|samba|scrcpy|dex|qidian|watch' } |
      ForEach-Object { [PSCustomObject]@{Hive=$k; Key=$_.Name; Val=(Get-ItemProperty $k).$_.$_Name} }
  }
}
Get-ChildItem "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup" -ErrorAction SilentlyContinue |
  Select-Object Name, LastWriteTime | Format-Table -AutoSize

Write-Host "=== 5. Current scrcpy / adb processes ===" -ForegroundColor Cyan
Get-Process scrcpy, adb -ErrorAction SilentlyContinue | Select-Object Name, Id, StartTime | Format-Table -AutoSize
Write-Host "ADB devices:"
adb devices -l 2>&1
