# Recycle the running Multi-WAN Monitor loop so it picks up the new phone_pool.ps1.
$state = 'E:\backup-j-drive-20261126\novel-writing\tools\phone_livestate.json'
$old = (Get-Content $state -Raw | ConvertFrom-Json).loopPid
"`nOld loop PID from state: $old"

# 1) stop the task (kills its powershell -Loop process)
Stop-ScheduledTask -TaskName 'Multi-WAN Monitor' -ErrorAction SilentlyContinue
Start-Sleep 2
"Task stopped. State before restart: healthy=$((Get-Content $state -Raw | ConvertFrom-Json).healthy)"

# 2) mark state unhealthy so the new loop's dedup guard does NOT back off
#    (it only defers when healthy=true AND a foreign fresh heartbeat exists)
$st = Get-Content $state -Raw | ConvertFrom-Json
$st.healthy = $false
$st | ConvertTo-Json -Depth 4 | Set-Content -Path $state -Encoding ascii
"State marked unhealthy"

# 3) start the task again -> a new -Loop process runs the NEW pool code
Start-ScheduledTask -TaskName 'Multi-WAN Monitor'
"Task started; waiting for first tick (pool build ~6s + startup)..."
Start-Sleep 45

# 4) verify: new loopPid, healthy restored, state carries the new Iface field
$new = Get-Content $state -Raw | ConvertFrom-Json
"New loop PID: $($new.loopPid)  (was $old)   healthy=$($new.healthy)  updated=$($new.updated)"
"Best: $($new.best.Endpoint) [$($new.best.Class)/$($new.best.Iface)]  (Iface field present: $($null -ne $new.best.PSObject.Properties['Iface']))"
"`nPool in new state:"
$new.pool | ForEach-Object { "  $($_.Endpoint) [$($_.Class)/$($_.Iface)] alive=$($_.Alive)" }
if ($new.loopPid -ne [string]$old -and $new.healthy) { "`nRECYCLE OK: new loop is running the MAC-anchored pool code" }
else { "`nRECYCLE INCOMPLETE: check task state" }

# 5) confirm a second tick 30s later proves the loop is alive (not one-shot)
Start-Sleep 35
$later = Get-Content $state -Raw | ConvertFrom-Json
"Second check: updated=$($later.updated) loopPid=$($later.loopPid) healthy=$($later.healthy)"
