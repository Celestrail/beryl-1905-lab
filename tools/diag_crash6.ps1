# Final diagnostics - look at specific crash indicators
$ErrorActionPreference = 'SilentlyContinue'

Write-Host "=== 1. Last crash/hang events (any date - look for recent BSOD or hang) ===" -ForegroundColor Cyan
$since = (Get-Date).AddDays(-14)
# 41 = unexpected shutdown, 1001 = critical app crash, 1074 = user-initiated shutdown, 6008 = unexpected shutdown
Get-WinEvent -FilterHashtable @{LogName='System'; Id=41,1001,1074,6008; StartTime=$since} |
  Select-Object TimeCreated, Id, LevelDisplayName, ProviderName, @{n='Msg';e={ ($_.Message -split "`n")[0] }} |
  Format-Table -Wrap 200

Write-Host "=== 2. Most recent 100 system events, any USB/network/ADB/RNDIS ===" -ForegroundColor Cyan
Get-EventLog -LogName 'System' -Newest 300 |
  Where-Object { $_.Message -match 'USB|RNDIS|Ethernet|ADB|Android|Samsung|Vention|Hub|device|driver' } |
  Select-Object -First 30 TimeWritten, EventID, Source |
  Format-Table -AutoSize

Write-Host "=== 3. Check for recent BSOD dumps ===" -ForegroundColor Cyan
Get-ChildItem "C:\Windows\Minidump\*.dmp" -ErrorAction SilentlyContinue |
  Sort-Object LastWriteTime -Descending |
  Select-Object Name, Length, LastWriteTime |
  Format-Table -AutoSize

Write-Host "=== 4. Check for recent full MEMORY.DMP ===" -ForegroundColor Cyan
Get-ChildItem "C:\Windows\MEMORY.DMP" -ErrorAction SilentlyContinue |
  Select-Object Name, Length, LastWriteTime | Format-List

Write-Host "=== 5. Check if phone is currently connected ===" -ForegroundColor Cyan
$phones = Get-CimInstance Win32_PnPSignedDriver -ErrorAction SilentlyContinue |
  Where-Object { $_.DeviceName -match 'Android|Samsung|Phone' }
if ($phones) {
  $phones | Select-Object DeviceName, Status | Format-Table -AutoSize
} else {
  Write-Host "No phone devices currently enumerated (not plugged in right now)" -ForegroundColor Yellow
}

Write-Host "=== 6. Check network adapter 'Ethernet' IP - is phone on 10.253.94.x? ===" -ForegroundColor Cyan
Get-NetIPAddress -InterfaceAlias 'Ethernet' -ErrorAction SilentlyContinue |
  Select-Object IPAddress, PrefixLength, InterfaceAlias, PrefixOrigin |
  Format-Table -AutoSize
