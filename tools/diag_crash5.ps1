$ErrorActionPreference = 'SilentlyContinue'

Write-Host "=== 1. googledrivefs31931 service - what is it? ===" -ForegroundColor Cyan
Get-CimInstance Win32_Service | Where-Object { $_.Name -match 'googledrivefs' -or $_.DisplayName -match 'Google Drive' } |
  Select-Object Name, DisplayName, State, StartMode, PathName | Format-List

Write-Host "=== 2. Last 25 googledrivefs events with full messages ===" -ForegroundColor Cyan
Get-EventLog -LogName 'System' -Newest 200 |
  Where-Object { $_.Source -match 'googledrivefs' } |
  Select-Object TimeWritten, EventID, Message |
  Select-Object -Last 25 | Format-List

Write-Host "=== 3. USB driver / USB stack state ===" -ForegroundColor Cyan
Get-CimInstance Win32_SystemDriver | Where-Object { $_.DisplayName -match 'USB|usb|Usb|RNDIS|Rndis' -or $_.Name -match 'usb|RNDIS' } |
  Select-Object Name, DisplayName, State, StartMode, PathName |
  Where-Object { $_.State -eq 'Running' } |
  Format-Table -Wrap 160

Write-Host "=== 4. RNDIS / ADB / Android / USB Composite services ===" -ForegroundColor Cyan
Get-Service | Where-Object { $_.DisplayName -match 'RNDIS|Android|ADB|USB|Composite|Smart Card' } |
  Select-Object Status, Name, DisplayName, StartType | Format-Table -AutoSize

Write-Host "=== 5. Network adapter 'Ethernet' - what is it actually wired to? ===" -ForegroundColor Cyan
$eth = Get-NetAdapter -Name 'Ethernet' -ErrorAction SilentlyContinue
$eth | Format-List Name, InterfaceDescription, Status, LinkSpeed, MacAddress, Ipv4Address
