# Deeper - system reboot/last-boot + USB power + any "reboot reason"
$ErrorActionPreference = 'SilentlyContinue'

Write-Host "=== 1. System reboot/shutdown events last 3 days ===" -ForegroundColor Cyan
$since = (Get-Date).AddDays(-3)
Get-WinEvent -FilterHashtable @{LogName='System'; Id=1074,6006,41,1001; StartTime=$since} |
  Select-Object TimeCreated, Id, ProviderName, @{n='Msg';e={ ($_.Message -split "`n")[0] }} |
  Format-Table -Wrap 160

Write-Host "=== 2. USB root / RNDIS / hub devices - with problem codes ===" -ForegroundColor Cyan
Get-CimInstance Win32_PnPSignedDriver |
  Where-Object { $_.DeviceName -match 'USB|Ethernet|Hub|RNDIS|Samsung|Android|ADB|Vention|Adb' } |
  ForEach-Object {
    [PSCustomObject]@{
      DeviceName    = $_.DeviceName
      Status        = $_.Status
      Problem       = $_.DriverProblemNumber
      DriverVer     = $_.DriverVersion
      DriverDate    = [string]$_.DriverDate
    }
  } | Format-Table -Wrap 160

Write-Host "=== 3. Kernel power events last 3 days ===" -ForegroundColor Cyan
Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-Kernel-Power'; StartTime=$since} |
  Select-Object -First 40 TimeCreated, Id, LevelDisplayName, @{n='Msg';e={ ($_.Message -split "`n")[0] }} |
  Format-Table -Wrap 160

Write-Host "=== 4. USB-Selective Suspend / power policy (if set off) ===" -ForegroundColor Cyan
powercfg /q SUB_SLEEP 2>&1
powercfg /q SUB_SLEEP SUSPEND 2>&1 | Select-String -Pattern 'SubGroup|GUID|CurrentPowerSetting'
