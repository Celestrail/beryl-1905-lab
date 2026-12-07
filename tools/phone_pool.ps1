# phone_pool.ps1 - multi-WAN pool resolver for PC<->phone links.
# Sources the LIVE endpoint set from the adb server (IP-agnostic: survives router reconfig),
# measures per-endpoint adbd latency, classifies links, and ranks them.
# Semantics:
#   latency pin (scrcpy/sndcpy/adb): Get-BestPhoneTarget -> lowest-avg-latency alive endpoint;
#     BNEP (44.x) is only chosen when no LAN leg is alive (the "last off wifi" guarantee).
#   bulk sum (1+1=2): Get-PhoneEndpointPool returns ALL alive endpoints so N parallel
#     transfers (one per endpoint) sum across the three physical links.

function Test-TcpPort {
    param([string]$HostIp, [int]$Port, [int]$TimeoutMs = 1200)
    try {
        $c = [Net.Sockets.TcpClient]::new()
        $ok = $c.ConnectAsync($HostIp, $Port).Wait($TimeoutMs)
        $r = $ok -and $c.Connected
        $c.Dispose()
        return $r
    } catch { return $false }
}

function Measure-TcpLatency {
    param([string]$HostIp, [int]$Port = 5555, [int]$Samples = 5)
    $t = @()
    for ($i = 0; $i -lt $Samples; $i++) {
        $sw = [Diagnostics.Stopwatch]::StartNew()
        try {
            $c = [Net.Sockets.TcpClient]::new()
            $ok = $c.ConnectAsync($HostIp, $Port).Wait(2000)
            if ($ok -and $c.Connected) { $sw.Stop(); $t += $sw.ElapsedMilliseconds }
            $c.Dispose()
        } catch {}
    }
    if (-not $t.Count) { return $null }
    [pscustomobject]@{ Min = ($t | Measure-Object -Minimum).Minimum; Avg = [int](($t | Measure-Object -Average).Average) }
}

# --- Stable anchors: MACs and interface names survive router IP reconfig. ---
# Phone side: each interface has its own (stable) MAC -> its own route. PC side:
# the three phone-relevant adapters each have a (stable) MAC -> live IP, re-read
# every time. Classing keys on these anchors, NEVER on any observed IP.
$script:PhoneIfaceClass = @{ 'pc0' = 'eth'; 'eth0' = 'eth'; 'rndis0' = 'eth'; 'wlan0' = 'wifi'; 'bt-pan' = 'bt-pan' }
$script:PhoneMacClass   = @{ 'fc1928612cfa' = 'eth'; '24181def5457' = 'wifi'; '88bd4534f764' = 'bt-pan' }
$script:PcMacRole       = @{ 'e454e86a410e' = 'eth'; 'bcfd0c4f241e' = 'wifi'; 'bcfd0c00d44c' = 'bt-pan' }
# BNEP default control channel: the PC<->phone PAN pool. The phone's bt-pan IP is
# ANY of these (Windows+Android assign from 192.168.44.0/28..), so aim sweeps it.
$script:BnepPool  = 1..14 | ForEach-Object { "192.168.44.$_" }
# LAN seeds are BOOTSTRAP ONLY (finding candidate IPs); they never determine class.
$script:LanSeeds = @('192.168.8.181', '192.168.8.185')

function Get-PcAdapterRoles {
    # Live IP of each phone-relevant PC adapter, keyed by its STABLE MAC.
    # Get-NetIPConfiguration does not reliably expose MacAddress (Bluetooth
    # Network Connection and Wi-Fi adapters in particular come back empty),
    # so the MAC comes from Get-NetAdapter and the IPv4 from Get-NetIPAddress
    # joined by InterfaceIndex.
    # Returns @{ 'eth' = <live ip>; 'wifi' = <live ip>; 'bt-pan' = <live ip> }
    $out = @{}
    try {
        foreach ($a in (Get-NetAdapter -ErrorAction SilentlyContinue)) {
            if (-not $a.MacAddress) { continue }
            $role = $script:PcMacRole[($a.MacAddress.ToLower() -replace '[-:]', '')]
            if (-not $role) { continue }
            $ip = (Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue |
                   Select-Object -First 1).IPAddress
            if ($ip) { $out[$role] = $ip }
        }
    } catch {}
    $out
}

function Test-SameSubnet {
    param([string]$Ip1, [string]$Ip2)
    if (-not $Ip1 -or -not $Ip2) { return $false }
    return ($Ip1.Split('.')[0..2] -join '.') -eq ($Ip2.Split('.')[0..2] -join '.')
}

function Classify-ByPcSide {
    # Which stable-MAC PC adapter's live /24 contains this endpoint IP?
    param([string]$Ip, [hashtable]$PcRoles)
    foreach ($role in @('bt-pan', 'eth', 'wifi')) {
        if ($PcRoles[$role] -and (Test-SameSubnet $Ip $PcRoles[$role])) { return $role }
    }
    return 'other'
}

function Get-PhoneIfaceMap {
    # Read the phone's live interface map (ip -> {Iface, Mac}) over one control
    # channel (adbd). Bounded; a dead channel just yields an empty map.
    param([string]$Control, [string]$Adb)
    $map = @{}
    if (-not $Control) { return $map }
    $lines = & $Adb -s "${Control}:5555" shell 'ip -4 -o addr show; echo ---SEP---; ip -o link show' 2>$null
    if (-not $lines) { return $map }
    $lines = @($lines)
    $sep = [array]::IndexOf($lines, '---SEP---')
    if ($sep -lt 0) { $addrLines = $lines; $linkLines = @() }
    else {
        $addrLines = if ($sep -gt 0) { $lines[0..($sep - 1)] } else { @() }
        $linkLines = if ($sep + 1 -lt $lines.Count) { $lines[($sep + 1)..($lines.Count - 1)] } else { @() }
    }
    $ifMacs = @{}
    foreach ($l in $linkLines) {
        $t = @($l -split '\s+' | Where-Object { $_ })
        if ($t.Count -ge 4 -and $t[2] -eq 'link/ether') { $ifMacs[$t[1]] = $t[3].ToLower() -replace '[-:]', '' }
    }
    foreach ($l in $addrLines) {
        $t = @($l -split '\s+' | Where-Object { $_ })
        if ($t.Count -ge 4 -and $t[2] -eq 'inet') {
            $ip = $t[3].Split('/')[0]
            if ($ip) { $map[$ip] = [pscustomobject]@{ Iface = $t[1]; Mac = $ifMacs[$t[1]] } }
        }
    }
    $map
}

function Classify-Endpoint {
    # MAC/interface-anchored class for one endpoint IP:
    #   1) phone-side live iface name (preferred), 2) phone-side iface MAC,
    #   3) PC-side stable-MAC adapter attribution, 4) intrinsic BNEP-pool subnet.
    param([string]$Ip, $IfaceMap, [hashtable]$PcRoles)
    $info = $IfaceMap[$Ip]
    if ($info -and $info.Iface) {
        if ($script:PhoneIfaceClass.ContainsKey($info.Iface)) {
            return [pscustomobject]@{ Class = $script:PhoneIfaceClass[$info.Iface]; Iface = $info.Iface; By = 'phone-iface' }
        }
        if ($info.Mac -and $script:PhoneMacClass.ContainsKey($info.Mac)) {
            return [pscustomobject]@{ Class = $script:PhoneMacClass[$info.Mac]; Iface = $info.Iface; By = 'phone-mac' }
        }
    }
    $pc = Classify-ByPcSide $Ip $PcRoles
    if ($pc -ne 'other') {
        $ifaceGuess = @('pc0', 'wlan0', 'bt-pan')[$([array]@('eth','wifi','bt-pan').IndexOf($pc))]
        return [pscustomobject]@{ Class = $pc; Iface = $ifaceGuess; By = 'pc-mac' }
    }
    if ($Ip -match '^192\.168\.44\.') { return [pscustomobject]@{ Class = 'bt-pan'; Iface = 'bt-pan'; By = 'bnep-pool' } }
    return [pscustomobject]@{ Class = 'other'; Iface = ''; By = 'unknown' }
}

function Get-PhoneEndpointPool {
    [CmdletBinding()]
    param(
        [string]$Adb = "C:\Users\__USER__\AppData\Local\Microsoft\WinGet\Packages\Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe\scrcpy-win64-v5.0.1\adb.exe",
        [int]$Samples = 5
    )
    # 1) MAC/interface-anchored discovery, IP-agnostic. The phone's CURRENT
    #    interface IPs (pc0/wlan0/bt-pan) are read live over a control channel,
    #    so a router reconfig that moves the LAN subnet is transparent:
    $pcRoles = Get-PcAdapterRoles
    $live = @()
    try {
        $live = & $Adb devices 2>$null | Select-Object -Skip 1 | ForEach-Object {
            if ($_ -match '^(\d+\.\d+\.\d+\.\d+):\d+\s+device') { $Matches[1] }
        }
    } catch {}
    # 2) AIM THE CONTROL CHANNEL VIA BLUETOOTH FIRST (BNEP pool sweep, stop at
    #    the first live address -- the phone has one bt-pan IP; probing behind it
    #    wastes 700ms dead timeouts). BNEP is only attempted while the PC-side
    #    bthpan adapter (stable MAC) is up; otherwise it cannot answer at all.
    #    Fallback: last-known LAN seeds, then remembered adb serials.
    $control = $null
    if ($pcRoles.ContainsKey('bt-pan')) {
        foreach ($ip in $script:BnepPool) {
            if (Test-TcpPort -HostIp $ip -Port 5555 -TimeoutMs 700) { $control = $ip; break }
        }
    }
    if (-not $control) { foreach ($ip in $script:LanSeeds) { if (Test-TcpPort -HostIp $ip -Port 5555 -TimeoutMs 700) { $control = $ip; break } } }
    if (-not $control) { foreach ($ip in @($live)) { if (Test-TcpPort -HostIp $ip -Port 5555 -TimeoutMs 700) { $control = $ip; break } } }
    # 3) the phone's live interface map over that channel: every current
    #    interface IP (MAC-anchored) becomes a pool candidate.
    $ifmap = Get-PhoneIfaceMap -Control $control -Adb $Adb
    $mapIps = @($ifmap.Keys | Where-Object { $script:PhoneIfaceClass.ContainsKey($ifmap[$_].Iface) })
    # 4) candidates: remembered serials + LAN seeds + live interface IPs
    #    (force arrayify: a scalar $live would string-concatenate onto the
    #    first seed instead of joining -- that silently dropped the LAN legs).
    $ips = @(@($live) + $script:LanSeeds + $mapIps + @($control) | Where-Object { $_ } | Select-Object -Unique)
    # 5) bounded TCP availability probe on all of them
    $alive = @{}
    foreach ($ip in $ips) { $alive[$ip] = Test-TcpPort -HostIp $ip -Port 5555 -TimeoutMs 700 }
    # 6) build the pool; class from MAC/interface anchors, never from IPs
    $pool = foreach ($ip in $ips) {
        $cls = Classify-Endpoint -Ip $ip -IfaceMap $ifmap -PcRoles $pcRoles
        [pscustomobject]@{
            Endpoint = "${ip}:5555"
            Ip       = $ip
            Class    = $cls.Class
            Iface    = $cls.Iface
            By       = $cls.By
            Alive    = [bool]$alive[$ip]
            MinMs    = [int]::MaxValue
            AvgMs    = [int]::MaxValue
        }
    }
    # 7) latency on the alive ones
    foreach ($e in $pool) {
        if (-not $e.Alive) { continue }
        $ms = Measure-TcpLatency -HostIp $e.Ip -Port 5555 -Samples $Samples
        if ($null -ne $ms) { $e.MinMs = $ms.Min; $e.AvgMs = $ms.Avg }
    }
    $pool | Sort-Object @{E = { -not $_.Alive } }, @{E = { if ($_.Class -eq 'bt-pan') { 1 } else { 0 } } }, @{E = { $_.AvgMs } }
}

function Get-BestPhoneTarget {
    [CmdletBinding()]
    param([int]$Samples = 5)
    $pool = Get-PhoneEndpointPool -Samples $Samples
    $alive = @($pool | Where-Object Alive)
    if (-not $alive.Count) { throw "no live phone endpoint (adbd unreachable on all legs)" }
    # LAN legs first; BNEP is the availability last-resort only
    $prefer = @($alive | Where-Object { $_.Class -ne 'bt-pan' })
    if (-not $prefer.Count) { $prefer = $alive }
    $best = $prefer | Select-Object -First 1
    [pscustomobject]@{
        Endpoint = $best.Endpoint
        Ip       = $best.Ip
        Class    = $best.Class
        Iface    = $best.Iface
        AvgMs    = $best.AvgMs
        PoolSize = $pool.Count
        Alive    = @($pool | Where-Object Alive).Count
    }
}

function Get-LivePhoneTarget {
    # Prefer the monitor's live state (phone_livestate.json) when fresh, else measure once.
    # Returns the same shape as Get-BestPhoneTarget (Endpoint, Ip, Class, AvgMs, ...) plus
    # Source ('livestate'|'measured') and Stale (bool) so callers can log where it came from.
    param(
        [string]$StateFile = (Join-Path $PSScriptRoot 'phone_livestate.json'),
        [int]$StaleAfterSec = 90,
        [int]$Samples = 5
    )
    $fromState = $false
    $stale = $true
    $best = $null
    if (Test-Path $StateFile) {
        try {
            $st = Get-Content $StateFile -Raw | ConvertFrom-Json
            $updatedDt = [DateTime]$st.updated
            $age = ((Get-Date) - $updatedDt).TotalSeconds
            if ($st.healthy -and $st.best -and $st.best.Endpoint -and ($age -le $StaleAfterSec)) {
                $best = [pscustomobject]@{
                    Endpoint = $st.best.Endpoint
                    Ip       = $st.best.Ip
                    Class    = $st.best.Class
                    Iface    = $st.best.Iface
                    AvgMs    = $st.best.AvgMs
                    PoolSize = $st.poolCount
                    Alive    = $st.aliveCount
                }
                $stale = $false
                $fromState = $true
            }
        } catch { $stale = $true }
    }
    if ($stale) {
        $best = Get-BestPhoneTarget -Samples $Samples
        $fromState = $false
    }
    $best | Add-Member -NotePropertyName Source -NotePropertyValue $(if ($fromState) { 'livestate' } else { 'measured' }) -Force
    $best | Add-Member -NotePropertyName Stale  -NotePropertyValue $stale -Force
    $best
}

# --- CLI (only when run directly, not when dot-sourced by the monitor/tools) ---
if ($PhonePoolQuiet) { return }
Write-Host "POOL:"
(Get-PhoneEndpointPool) | Format-Table -AutoSize
$best = Get-BestPhoneTarget
Write-Host "BEST (latency pin): $($best.Endpoint) [$($best.Class)] avg=$($best.AvgMs)ms ; alive=$($best.Alive)/$($best.PoolSize)"

