$ErrorActionPreference = 'Continue'
# Stop my dex processes (NOT the unrelated qidian/mcp bridge ones).
@(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
   Where-Object { $_.CommandLine -match 'dex_f1_relay|dex_capture' }) |
   ForEach-Object { Write-Host "Killing my dex PID $($_.ProcessId)"; Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
@(Get-CimInstance Win32_Process -Filter "Name='scrcpy.exe'" -ErrorAction SilentlyContinue |
   Where-Object { $_.CommandLine -match '--no-video' }) |
   ForEach-Object { Write-Host "Killing scrcpy PID $($_.ProcessId)"; Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Write-Host "cleaned up my processes"
