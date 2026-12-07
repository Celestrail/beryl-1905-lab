# phone_multiwan_monitor.ps1 - LIVE multi-WAN monitor for PC<->phone links.
# Re-measures the endpoint pool on a timer and re-points the active target when a
# better leg appears or the current one dies, publishing to a shared state file
# that the operational tools (scrcpy/sndcpy/samba/qidian) read for instant switching.
#
# Usage:
#   powershell -File phone_multiwan_monitor.ps1                 # one-shot tick (default)
#   powershell -File phone_multiwan_monitor.ps1 -Loop -IntervalSec 30   # resident loop
#   powershell -File phone_multiwan_monitor.ps1 -RegisterTask  # install the scheduled task
#   powershell -File phone_multiwan_monitor.ps1 -ShowState     # print current state
#
# Hysteresis (prevents flapping on a 1-tick latency blip):
#   - switch away from the current pin when: it dies, OR a candidate beats it by
#     >= -SwitchPct (default 25%) latency AND has been the top candidate on 2 consecutive ticks.
#   - BNEP (44.x) is only ever selected when no LAN leg is alive.

param(
    [switch]$Loop,
    [int]$IntervalSec = 30,
    [switch]$RegisterTask,
    [switch]$ShowState,
    [double]$SwitchPct = 25.0,
    [int]$ConsecutiveTicks = 2,
    [string]$StateFile = (Join-Path $PSScriptRoot 'phone_livestate.json')
)

$PhonePoolQuiet = $true   # suppress the pool script's CLI banner when we only want its functions
. (Join-Path $PSScriptRoot 'phone_pool.ps1')

function Read-State { param([string]$Path)
    if (-not (Test-Path $Path)) { return $null }
    try { return (Get-Content $Path -Raw | ConvertFrom-Json) } catch { return $null }
}

function Write-State { param($Obj, [string]$Path)
    $Obj | ConvertTo-Json -Depth 4 | Set-Content -Path $Path -Encoding ascii
}

function Run-Tick {
    param([string]$Path, [double]$Pct, [int]$Cons)
    $pool = $null
    try { $pool = Get-PhoneEndpointPool } catch {
        # keep publishing the last known state so tools still have something; record staleness
        $prev = Read-State $Path
        if ($prev) { $prev.healthy = $false; $prev.error = (Get-PriorErrorText); Write-State $prev $Path }
        return $prev
    }
    $alive = @($pool | Where-Object Alive)
    # candidate ranking: LAN first, lowest avg; BNEP only if no LAN alive
    $lanAlive = @($alive | Where-Object { $_.Class -ne 'bt-pan' })
    $rank = $pool | Where-Object Alive | Sort-Object @{E = { if ($_.Class -eq 'bt-pan') { 1 } else { 0 } } }, @{E = { $_.AvgMs } }
    $top = $rank | Select-Object -First 1
    $second = $rank | Select-Object -Skip 1 -First 1

    $prev = Read-State $Path
    $cur = $null
    if ($prev -and $prev.best) { $cur = $prev.best }

    # track consecutive top-candidate identity
    $topKey = $top.Endpoint
    $streak = 0
    if ($prev -and $prev.topStreakKey -eq $topKey) { $streak = [int]$prev.topStreak + 1 } else { $streak = 1 }

    # decide the new pin
    $newBest = $cur
    $reason = 'hold'
    if (-not $cur) {
        if ($top) { $newBest = $top; $reason = 'initial' }
    } else {
        $curAlive = @($alive | Where-Object { $_.Endpoint -eq $cur.Endpoint })
        if (-not $curAlive.Count) {
            $newBest = $top; $reason = 'current-pin-dead'
        } elseif ($top.Endpoint -ne $cur.Endpoint) {
            $curMs = ($curAlive | Select-Object -First 1).AvgMs
            $topMs = $top.AvgMs
            $better = (($curMs - $topMs) / [math]::Max($curMs, 1)) * 100
            if (($streak -ge $Cons) -and ($better -ge $Pct)) {
                $newBest = $top; $reason = ('better-leg (+{0:N1}%, streak {1})' -f $better, $streak)
            }
        } else {
            # same endpoint; refresh its numbers
            $newBest = $top; $reason = 'refresh'
        }
    }

    $state = [pscustomobject]@{
        best        = $newBest
        reason      = $reason
        pool        = @($pool)
        aliveCount  = @($alive).Count
        poolCount   = $pool.Count
        topStreakKey = $topKey
        topStreak   = $streak
        switchPct   = $Pct
        intervalSec = $IntervalSec
        healthy     = $true
        updated     = (Get-Date).ToString('s')
    }
    Write-State $state $Path
    if ($reason -notin @('hold', 'refresh')) {
        Write-Host ("[{0}] SWITCH -> {1} ({2}; prev {3})" -f (Get-Date -Format 'HH:mm:ss'), $newBest.Endpoint, $reason, $(if ($cur) { $cur.Endpoint } else { 'none' }))
    } else {
        Write-Host ("[{0}] {1} -> {2} (alive {3}/{4})" -f (Get-Date -Format 'HH:mm:ss'), $reason, $newBest.Endpoint, $state.aliveCount, $state.poolCount)
    }
    return $state
}

function Get-PriorErrorText {
    $e = $Error | Select-Object -Last 1
    if ($e) { return ("{0}" -f $e) } else { return 'pool measurement failed' }
}

if ($ShowState) {
    $s = Read-State $StateFile
    if ($null -eq $s) { Write-Host 'no state file yet (run a tick first)' } else {
        Write-Host ("best=" + $s.best.Endpoint + "  reason=" + $s.reason + "  healthy=" + $s.healthy + "  updated=" + $s.updated)
        $s.pool | Format-Table -AutoSize
    }
    exit 0
}

if ($RegisterTask) {
    # Install/refresh a scheduled task that keeps the loop alive:
    # - at startup and every 5 minutes, run the script in -Loop mode.
    # - the loop self-de-dupes: if a live loop already owns the state file (fresh heartbeat), the new
    #   instance exits immediately, so the repeat is harmless.
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$((Join-Path $PSScriptRoot 'phone_multiwan_monitor.ps1'))`" -Loop -IntervalSec $IntervalSec"
    $triggerStart = New-ScheduledTaskTrigger -AtStartup
    $triggerRepeat = New-ScheduledTaskTrigger -Once (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5) -RepeatIndefinitely
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
    # run whether or not logged on; no execution-time limit so the loop lives
    $reg = Register-ScheduledTask -TaskName 'Multi-WAN Monitor' -Action $action -Trigger @($triggerStart, $triggerRepeat) -Settings $settings -User 'SYSTEM' -Force
    Write-Host "Scheduled task 'Multi-WAN Monitor' registered: $($reg.Tasks[0].TaskName) (state=$($reg.State))"
    exit 0
}

if ($Loop) {
    # De-dupe: only one live loop. If a fresh heartbeat (< 2x interval) is present and this process
    # is not the one that wrote it, exit so the scheduler can safely fire repeatedly.
    Write-Host "Multi-WAN monitor loop starting (interval ${IntervalSec}s, switch>=${SwitchPct}%, streak>=$ConsecutiveTicks)"
    while ($true) {
        # one-shot guard: if another loop heartbeat is fresh, back off to avoid double loops
        $s = Read-State $StateFile
        if ($s -and $s.healthy) {
            $age = ((Get-Date) - [DateTime]::Parse($s.updated)).TotalSeconds
            $other = $s.loopPid
            if (($age -lt ($IntervalSec * 2)) -and ($null -ne $other) -and ($other -ne "unknown") -and ("$other" -ne "$PID")) {
                # another loop is already doing the work
                Write-Host ("[" + (Get-Date -Format 'HH:mm:ss') + "] another loop is fresh (age {0:N0}s); exiting to avoid duplicate." -f $age)
                exit 0
            }
        }
        $st = Run-Tick -Path $StateFile -Pct $SwitchPct -Cons $ConsecutiveTicks
        if ($st) { $st | Add-Member -NotePropertyName loopPid -NotePropertyValue $PID -Force; Write-State $st $StateFile }
        Start-Sleep -Seconds $IntervalSec
    }
} else {
    $s = Run-Tick -Path $StateFile -Pct $SwitchPct -Cons $ConsecutiveTicks
    if ($s) { $s | Add-Member -NotePropertyName loopPid -NotePropertyValue $PID -Force; Write-State $s $StateFile }
}
