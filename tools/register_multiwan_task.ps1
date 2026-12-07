# register_multiwan_task.ps1 - register 'Multi-WAN Monitor' as an AtStartup task.
# The loop runs indefinitely and self-dedupes; the scheduled task only needs to
# re-start it at boot so the live monitor survives reboots. Runs as SYSTEM.
param([string]$Script = 'E:\backup-j-drive-20261126\novel-writing\tools\phone_multiwan_monitor.ps1', [int]$IntervalSec = 30)

$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument ("-NoProfile -ExecutionPolicy Bypass -File `"$Script`" -Loop -IntervalSec $IntervalSec")
$trigStart = New-ScheduledTaskTrigger -AtStartup
$settings  = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew

$reg = Register-ScheduledTask -TaskName 'Multi-WAN Monitor' -Action $action -Trigger $trigStart -Settings $settings -User 'SYSTEM' -Force
"registered: state=$($reg.Tasks[0].State)"
$t = Get-ScheduledTask -TaskName 'Multi-WAN Monitor'
$t | Select-Object TaskName, State | Format-Table -AutoSize
"action: $($t.Actions[0].Execute) $($t.Actions[0].Arguments)"
"triggers: $($t.Triggers.Count)"
