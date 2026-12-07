# Diagnostics for PC crashes on phone connection
$ErrorActionPreference = 'SilentlyContinue'

Write-Host "=== 1. System event log: recent errors/critical ===" -ForegroundColor Cyan
$since = (Get-Date).AddDays(-7)
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$since} |
  Where-Object { $_.LevelDisplayName -in 'Error','Critical' } |
  Select-Object TimeCreated, Id, ProviderName, @{n='Msg';e={ ($_.Message -split "`n")[0] }} |
  Sort-Object TimeCreated -Descending | Select-Object -First 40 |
  Format-Table -Wrap 120

Write-Host "=== 2. Application log: recent errors/critical ===" -ForegroundColor Cyan
Get-WinEvent -FilterHashtable @{LogName='Application'; StartTime=$since} |
  Where-Object { $_.LevelDisplayName -in 'Error','Critical' } |
  Select-Object TimeCreated, Id, ProviderName, @{n='Msg';e={ ($_.Message -split "`n")[0] }} |
  Sort-Object TimeCreated -Descending | Select-Object -First 40 |
  Format-Table -Wrap 120

Write-Host "=== 3. Crash dumps (memory.dmp + minidumps) ===" -ForegroundColor Cyan
Get-ChildItem 'C:\Windows\MEMORY.DMP','C:\Windows\Minidump\*.dmp' |
  Sort-Object LastWriteTime -Descending | Select-Object -First 15 |
  Format-Table Name, Length, LastWriteTime

Write-Host "=== 4. USB / Ethernet / Samsung devices with problem status ===" -ForegroundColor Cyan
Get-CimInstance Win32_PnPSignedDriver |
  Where-Object { $_.DeviceName -match 'Samsung|USB|Ethernet|Hub|RNDIS|Vention|ADB|Android|Adb' } |
  Select-Object DeviceName, Status, DriverVersion, DriverDate |
  Sort-Object DeviceName | Format-Table -Wrap 120
