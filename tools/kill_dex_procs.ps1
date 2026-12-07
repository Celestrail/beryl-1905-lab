$ErrorActionPreference = 'Continue'
# Kill any lingering dex_f1_relay / dex_capture python processes.
@(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
   Where-Object { $_.CommandLine -match 'dex_(f1_relay|capture)' }) |
   ForEach-Object {
       Write-Host "Killing PID $($_.ProcessId)"
       Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
   }
Start-Sleep -Milliseconds 400
Write-Host "Remaining dex processes:"
@(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
   Where-Object { $_.CommandLine -match 'dex_' }) |
   ForEach-Object { Write-Host "  PID $($_.ProcessId): $($_.CommandLine)" }
Write-Host "(done)"
