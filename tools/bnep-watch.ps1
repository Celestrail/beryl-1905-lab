# bnep-watch.ps1  --  reboot-proof BNEP/PAN link watcher + auto-reconnect (PC side)
#
# Runs from a Task Scheduler entry every ~90s and at boot. Detects when the
# phone's Bluetooth-PAN (BNEP) link has dropped and re-connects it headlessly,
# so the "always-on Bluetooth aim channel" the resolvers depend on stays alive.
#
# Reboot-proof: Task Scheduler (triggers at startup + repeating interval), so it
# survives a PC restart with no user action. No console needed.
#
# What it does each pass:
#   1) Read the current bthpan IPv4 (192.168.44.x = BNEP up).
#   2) If up  -> strip any BNEP default-route hijack, done.
#   3) If down-> re-associate headlessly (adapter cycle + bthpan service nudge,
#                re-enabling BNEP toward the paired S9+). Verify; if it came
#                back, strip the hijack. If it did NOT, raise a visible toast +
#                log marker so you know to tap "Connect using -> Personal Area
#                Network" once on the phone/PC (Windows has no full CLI for the
#                final association gesture).
#
# Log:  %LOCALAPPDATA%\SamsungPCDrive\bnep-watch.log

$ErrorActionPreference = 'Continue'
$logDir = Join-Path $env:LOCALAPPDATA 'SamsungPCDrive'
if (-not (Test-Path $logDir)) { New-Item -ItemType Directory -Force -Path $logDir | Out-Null }
$log = Join-Path $logDir 'bnep-watch.log'
function Log([string]$m) {
    try { Add-Content -Path $log -Value ("{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m) } catch {}
}

# --- helpers -----------------------------------------------------------------
function Get-BthpanIPv4 {
    $a = Get-NetAdapter -Name 'Bluetooth Network Connection' -ErrorAction SilentlyContinue
    if (-not $a -or $a.Status -ne 'Up') { return $null }
    $ip = Get-NetIPAddress -InterfaceIndex $a.IfIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -like '192.168.44.*' } | Select-Object -First 1
    if ($ip) { return $ip.IPAddress }
    return $null
}
function Strip-BnepDefaultRoute {
    # BNEP/NAP installs 0.0.0.0/0 -> 192.168.44.x on bthpan; remove it so the PC
    # keeps its real internet on the wired/switch interface, not the phone link.
    try {
        $r = Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue |
             Where-Object { $_.NextHop -like '192.168.44.*' }
        foreach ($x in $r) {
            & route delete 0.0.0.0 0.0.0.0 $x.NextHop 2>$null | Out-Null
            Log "stripped BNEP default-route hijack ($($x.NextHop))"
        }
    } catch {}
}
function Toast-Alert([string]$msg) {
    # Fire a Windows balloon/toast so a down BNEP link is visible, not silent.
    try {
        $w = New-Object -ComObject WScript.Shell
        [void]$w.Popup($msg, 15, 'BNEP link down', 48)
    } catch {}
}

# --- main --------------------------------------------------------------------
$up = Get-BthpanIPv4
if ($up) {
    Strip-BnepDefaultRoute
    Log "BNEP UP on ${up}; route clean"
    exit 0
}

# BNEP is down. Attempt headless re-association.
Log "BNEP DOWN -- attempting re-association"
# 1) Power-cycle the bthpan adapter (re-runs BNEP discovery toward the paired device).
try {
    $a = Get-NetAdapter -Name 'Bluetooth Network Connection' -ErrorAction SilentlyContinue
    if ($a) {
        if ($a.Status -eq 'Up') { Disable-NetAdapter -Name $a.Name -Confirm:$false -ErrorAction SilentlyContinue }
        Enable-NetAdapter -Name $a.Name -Confirm:$false -ErrorAction SilentlyContinue
    }
} catch {}
# 2) Nudge the PAN services so the profile re-registers.
Restart-Service bthpan -Force -ErrorAction SilentlyContinue
Restart-Service bthport -Force -ErrorAction SilentlyContinue

# 3) Give it a few seconds, then verify.
$recovered = $false
for ($i = 0; $i -lt 6; $i++) {
    Start-Sleep -Seconds 2
    if (Get-BthpanIPv4) { $recovered = $true; break }
}
if ($recovered) {
    Strip-BnepDefaultRoute
    Log "BNEP re-association SUCCEEDED (headless)"
} else {
    Log "BNEP re-association FAILED headlessly -- manual tap needed"
    Toast-Alert 'Bluetooth PAN to the phone is DOWN. On the S9+ / PC: reconnect the device as a Personal Area Network (one tap).'
}
