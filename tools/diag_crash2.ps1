# Diagnostics for PC freeze/hang on phone connection
$ErrorActionPreference = 'SilentlyContinue'

Write-Host "=== 1. System log: all recent Critical/Warning (any level) ===" -ForegroundColor Cyan
$since = (Get-Date).AddDays(-3)
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$since} |
  Where-Object { $_.Level -le 3 } |
  Select-Object TimeCreated, Id, LevelDisplayName, ProviderName, @{n='Msg';e={ ($_.Message -split "`n")[0] }} |
  Sort-Object TimeCreated -Descending | Select-Object -First 60 |
  Format-Table -Wrap 120

Write-Host "=== 2. Look for USB / ADB / Ethernet device-add-remove events ===" -ForegroundColor Cyan
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$since} |
  Where-Object { $_.Message -match 'USB|Ethernet|RNDIS|Samsung|ADB|device' -and $_.Id -in 10,11,14,15 } |
  Select-Object TimeCreated, Id, ProviderName, @{n='Msg';e={ ($_.Message -split "`n")[0] }} |
  Sort-Object TimeCreated -Descending | Select-Object -First 40 |
  Format-Table -Wrap 120

Write-Host "=== 3. WER fault reports (app hangs/crashes) ===" -ForegroundColor Cyan
Get-WinEvent -FilterHashtable @{LogName='Application'; StartTime=$since; ProviderName='Windows Error Reporting'} |
  Select-Object TimeCreated, Id, @{n='Msg';e={ ($_.Message -split "`n")[0] }} |
  Sort-Object TimeCreated -Descending | Select-Object -First 30 |
  Format-Table -Wrap 120

Write-Host "=== 4. Current USB / Ethernet devices ===" -ForegroundColor Cyan
Get-CimInstance Win32_PnPSignedDriver |
  Where-Object { $_.DeviceName -match 'USB|Ethernet|Hub|RNDIS|Samsung|ADB|Android|Vention|RND' -or $_.DeviceClass -match 'USB|Net' } |
  Select-Object DeviceName, Status, DriverVersion |
  Sort-Object DeviceName | Format-Table -Wrap 120

Write-Host "=== 5. Network adapters with MAC + driver + status ===" -ForegroundColor Cyan
Get-NetAdapter | Select-Object Name, InterfaceDescription, Status, LinkSpeed, MacAddress | Format-Table -AutoSize
