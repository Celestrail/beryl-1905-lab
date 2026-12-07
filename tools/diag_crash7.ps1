$ErrorActionPreference = 'SilentlyContinue'

Write-Host "=== Live kernel (WATCHDOG) reports - kernel hangs since 2026-10-02 ===" -ForegroundColor Cyan
Get-ChildItem "C:\Windows\LiveKernelReports\WATCHDOG\*.dmp" | Sort-Object LastWriteTime |
  Format-Table Name, Length, LastWriteTime

Write-Host "=== Full WATCHDOG dump content (text) ===" -ForegroundColor Cyan
$w = Get-Content "C:\Windows\LiveKernelReports\WATCHDOG\WATCHDOG-20261002-1016.dmp" -Raw -ErrorAction SilentlyContinue
if ($w) { Write-Host $w.Substring(0, [Math]::Min(3000,$w.Length)) } else { Write-Host "binary / not readable" }

Write-Host "=== ResourceTimeout dumps ===" -ForegroundColor Cyan
Get-ChildItem "C:\Windows\LiveKernelReports\ResourceTimeout\*" | Format-Table Name,Length,LastWriteTime

Write-Host "=== Check whether recent crash window (last 48h) has ANY kernel dump ===" -ForegroundColor Cyan
$recent = Get-ChildItem "C:\Windows\LiveKernelReports\*", "C:\Windows\Minidump\*" -Recurse -ErrorAction SilentlyContinue |
  Where-Object { $_.LastWriteTime -gt (Get-Date).AddHours(-48) }
if ($recent) { $recent | Format-Table Name,Length,LastWriteTime } else {
  Write-Host "No kernel/BSOD dump in last 48h."
  Write-Host "=> If the PC 'crashes' (freezes/resets) WITHOUT a dump, that points to a hardware power/reset hang, not a Windows driver BSOD."
}

Write-Host "=== Current uptime & last boot ===" -ForegroundColor Cyan
$os = Get-CimInstance Win32_OperatingSystem
[math]::Round(($os.LastBootUpTime - $os.LocalDateTime).TotalMinutes) + " min to last boot? (LastBootUpTime local: " + $os.LastBootUpTime + ")"
Get-CimInstance Win32_ComputerSystem | Select-Object LastBootUpTime, SystemName | Format-List
