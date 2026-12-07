# Deeper diagnostics - no errors visible in recent logs, so look wider
$ErrorActionPreference = 'SilentlyContinue'

Write-Host "=== 1. Any WER crash reports last 30 days ===" -ForegroundColor Cyan
$wer = Get-WinEvent -FilterHashtable @{LogName='Application'; ProviderName='Windows Error Reporting'} -MaxEvents 50 -ErrorAction SilentlyContinue
$wer | Select-Object TimeCreated, Id, LevelDisplayName | Format-Table -AutoSize

Write-Host "=== 2. Hang detection events (bugcheck 0xC000021A / hangs) ===" -ForegroundColor Cyan
Get-WinEvent -FilterHashtable @{LogName='System'; Id=1001,41,6008} -ErrorAction SilentlyContinue |
  Select-Object TimeCreated, Id, LevelDisplayName, ProviderName, @{n='Msg';e={ ($_.Message -split "`n")[0] }} |
  Format-Table -Wrap 120

Write-Host "=== 3. Power / USB reset events ===" -ForegroundColor Cyan
Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-Kernel-Power','USB','USBXHCI'} -ErrorAction SilentlyContinue |
  Select-Object -First 30 TimeCreated, Id, ProviderName, @{n='Msg';e={ ($_.Message -split "`n")[0] }} |
  Format-Table -Wrap 120

Write-Host "=== 4. Last 100 System events (regardless of level) - anything USB/RNDIS ===" -ForegroundColor Cyan
Get-WinEvent -FilterHashtable @{LogName='System'} -MaxEvents 200 |
  Where-Object { $_.Message -match 'USB|RNDIS|Ethernet' } |
  Select-Object TimeCreated, Id, ProviderName, @{n='Msg';e={ ($_.Message -split "`n")[0] }} |
  Format-Table -Wrap 120

Write-Host "=== 5. RUNDLL / USB driver events - device tree changes ===" -ForegroundColor Cyan
Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-Kernel-PnP'} -MaxEvents 50 |
  Where-Object { $_.Message -match 'USB|Ethernet|RNDIS|Samsung|Hub' } |
  Select-Object TimeCreated, Id, @{n='Msg';e={ ($_.Message -split "`n")[0] }} |
  Format-Table -Wrap 120
