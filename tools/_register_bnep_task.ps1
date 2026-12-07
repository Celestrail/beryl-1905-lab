# Register-BnepWatcherTask.ps1 - reboot-proof scheduled task for bnep-watch.ps1
# Uses the ALWAYS-PRESENT Windows PowerShell 5.1 full path so the task action
# resolves regardless of the task's PATH (avoids 0x80070490 not-found).
$ErrorActionPreference = 'Stop'
$task       = 'BNEP Watcher'
$scriptPath = 'E:\backup-j-drive-20261126\novel-writing\tools\bnep-watch.ps1'
$psExe      = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"

if (-not (Test-Path $scriptPath)) { throw "watcher script missing: $scriptPath" }

$action    = New-ScheduledTaskAction -Execute $psExe -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$scriptPath`""
$trigStart = New-ScheduledTaskTrigger -AtStartup
$trigRepeat = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Seconds 90) -RepetitionDuration (New-TimeSpan -Days 3650)
$settings  = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([timespan]::Zero) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited

Unregister-ScheduledTask -TaskName $task -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $task -Action $action -Trigger @($trigStart,$trigRepeat) -Settings $settings -Principal $principal -Force | Select-Object TaskName,State | Format-Table -AutoSize
Start-ScheduledTask -TaskName $task
Write-Host "OK: '$task' registered + started (action = $psExe)"
Get-ScheduledTask -TaskName $task | Get-ScheduledTaskInfo | Select-Object LastRunTime,LastTaskResult | Format-List
