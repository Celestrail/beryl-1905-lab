# phone_route.ps1 - shared route-aware phone ADB target selector (DeX tools).
# Dot-source it:   . (Join-Path $PSScriptRoot 'phone_route.ps1')
# then:            $tgt = Get-PhoneAdbTarget   # -> "ip:5555" on the best live link
#
# Keying on "which IP answers" is route-blind: with the phone's Wi-Fi up, .181
# resolves (on the switch) to the phone's wlan0 MAC, i.e. a Wi-Fi route, even
# when the dedicated wired pc0 link is up. So we select by the phone's LIVE
# LINK STATE, not the IP. Each phone interface has its own MAC -> its own route:
#
#   iface   role                    preferred?
#   -----   ----------------------  ----------
#   pc0     wired RNDIS/eth        YES  (both-side ethernet; always revert here)
#   wlan0   phone Wi-Fi           fallback
#   bt-pan  Bluetooth PAN/BNEP    last resort
#
# IPs on these interfaces MOVE when the router is reconfigured, so we read each
# interface's LIVE IPv4 from the phone and never hardcode one.

$ErrorActionPreference = 'Stop'

# --- locate adb ---
function Find-PhoneAdb {
    if (Test-Path -LiteralPath 'C:\Program Files\ADB\platform-tools\adb.exe') {
        return 'C:\Program Files\ADB\platform-tools\adb.exe'
    }
    $winget = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages'
    if (Test-Path -LiteralPath $winget) {
        $adb = Get-ChildItem -Path $winget -Filter 'Genymobile.scrcpy_*' -Directory -ErrorAction SilentlyContinue |
               Get-ChildItem -Recurse -Filter 'adb.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($adb) { return $adb.FullName }
        $plat = Get-ChildItem -Path $winget -Filter 'Google.PlatformTools_*' -Directory -ErrorAction SilentlyContinue |
                Get-ChildItem -Recurse -Filter 'adb.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($plat) { return $plat.FullName }
    }
    $cmd = Get-Command adb.exe -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    throw 'adb.exe not found'
}

# Bounded TCP connect test (avoids the ~30s hang when a host is down).
function Test-TcpPort([string]$HostIp, [int]$port, [int]$ms = 900) {
    try {
        $c = [Net.Sockets.TcpClient]::new()
        $ok = $c.ConnectAsync($HostIp, $port).Wait($ms)
        $r = $ok -and $c.Connected
        $c.Dispose()
        return $r
    } catch { return $false }
}

# Run an adb subcommand with a hard wall-clock bound so a dead host can't wedge
# the resolver. Returns stdout as a string (empty on failure/timeout).
# Uses System.Diagnostics.Process + ProcessStartInfo.ArgumentList (NOT Start-Process
# -ArgumentList): ArgumentList passes each element as a distinct, correctly-quoted
# argv entry, so a single 'shell' command containing spaces/pipes survives intact
# all the way to adbd. (Start-Process joins the array into one string and drops the
# multi-token shell arg, which is why the interface probe used to come back empty.)
function Invoke-BoundedAdb([string]$AdbPath, [string[]]$AdbArgs, [int]$ms = 4000) {
    try {
        $psi = [System.Diagnostics.ProcessStartInfo]::new()
        $psi.FileName = $AdbPath
        foreach ($a in $AdbArgs) { [void]$psi.ArgumentList.Add($a) }
        $psi.UseShellExecute = $false
        $psi.CreateNoWindow = $true
        $psi.RedirectStandardOutput = $true
        $psi.RedirectStandardError = $true
        $proc = [System.Diagnostics.Process]::Start($psi)
        # Drain both streams to avoid deadlocks on the bounded child.
        $outTask = $proc.StandardOutput.ReadToEndAsync()
        $errTask = $proc.StandardError.ReadToEndAsync()
        if (-not $proc.WaitForExit($ms)) {
            try { $proc.Kill() } catch {}
            return ''
        }
        $stdout = $outTask.Result
        return $stdout
    } catch {
        return ''
    }
}

# Single-quoted here-string: literal to PowerShell, contains NO double-quote
# characters, so it is safe to hand to Start-Process as one adb argument. The
# phone's sh parses the single-quoted awk program and printf format itself.
# Emits iface|mac|ip|carrier|operstate (5 fields).
$phone_probe_script = @'
for n in pc0 eth0 rndis0 wlan0 bt-pan; do [ -e /sys/class/net/$n ] || continue; m=$(cat /sys/class/net/$n/address 2>/dev/null); a=$(ip -4 -o addr show dev $n 2>/dev/null | awk '{print $4}' | cut -d/ -f1 | head -1); c=$(cat /sys/class/net/$n/carrier 2>/dev/null); o=$(cat /sys/class/net/$n/operstate 2>/dev/null); printf '%s|%s|%s|%s|%s\n' $n ${m:-} ${a:-} ${c:-} ${o:-}; done
'@

# Measure the adbd command round-trip latency (ms) on a connected serial. A
# saturated link (e.g. other work using up both-side ethernet/USB) queues adbd
# commands and this spikes; the switch/Wi-Fi route stays fast. -1 if the target
# does not answer within the bound.
function Measure-AdbLatency([string]$AdbPath, [string]$serial, [int]$ms = 2000) {
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $out = Invoke-BoundedAdb $AdbPath @('-s', $serial, 'shell', 'echo ok') $ms
    $sw.Stop()
    if ($out -and $out.Trim() -eq 'ok') { return [double]$sw.ElapsedMilliseconds }
    return -1.0
}

# Returns the best-route ADB serial ("ip:5555") by reading the phone's live link
# state over whichever seed channel is currently up. Never throws; falls back to
# the first reachable seed, else the preferred wired seed.
function Get-PhoneAdbTarget {
    param([string]$Adb = '', [int]$ConnectMs = 4000)
    if (-not $Adb) { $Adb = Find-PhoneAdb }

    # BNEP (PAN) pool: Windows + Android assign 192.168.44.0/28, so the phone's
    # bt-pan IP can be any of these -- aim must sweep the pool, not .1 only.
    $bnepPool = @('192.168.44.1','192.168.44.2','192.168.44.3','192.168.44.4',
                  '192.168.44.5','192.168.44.6','192.168.44.7','192.168.44.8',
                  '192.168.44.9','192.168.44.10','192.168.44.11','192.168.44.12',
                  '192.168.44.13','192.168.44.14')

    # 1) AIM THE DEVICE THROUGH BLUETOOTH FIRST: the BNEP PAN segment is a
    #    direct PC<->phone link -- easy, fast, and immune to router reconfig.
    #    It is the stable control channel for reading every phone interface.
    #    Only if the PAN channel is down do we fall back to remembered serials
    #    / last-known switch seeds.
    $remembered = @()
    $devOut = Invoke-BoundedAdb $Adb @('devices', '-l') $ConnectMs
    foreach ($line in ($devOut -split "`n")) {
        if ($line -match '^(\d+\.\d+\.\d+\.\d+):5555\s+device\b') { $remembered += $Matches[1] }
    }
    $seedIps = @('192.168.8.181', '192.168.8.185')
    $control = $null
    # (a) aim via Bluetooth BNEP pool: pure-TCP probe FIRST (zero adbd traffic,
    #     so sweeping the pool never floods the 3 Mbps link), then adb-connect
    #     only the one address that answers.
    foreach ($ip in $bnepPool) {
        if (-not (Test-TcpPort $ip 5555 700)) { continue }
        $null = Invoke-BoundedAdb $Adb @('connect', "${ip}:5555") $ConnectMs
        $control = $ip
        break
    }
    # (b) fallback: remembered serials, then last-known switch seeds -- also
    #     TCP-first so a dead remembered IP costs only a socket timeout.
    if (-not $control) {
        foreach ($s in @(($remembered + $seedIps) | Select-Object -Unique)) {
            if (-not (Test-TcpPort $s 5555 900)) { continue }
            $null = Invoke-BoundedAdb $Adb @('connect', "${s}:5555") $ConnectMs
            $control = $s
            break
        }
    }

    # 2) Read the phone's live interfaces over that channel. Each row is
    #    iface|mac|ip|carrier|operstate -- the MAC anchors the link CLASS.
    #    The probe script is base64-transported (single clean token) so the
    #    embedded $(...)/awk/quotes survive the PowerShell->adb->adbd hop that
    #    mangles a raw multi-token shell command; adbd decodes and runs it.
    if ($control) {
        $b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($phone_probe_script))
        # The probe gets a longer budget than the default: this is the one adbd
        # call that carries the whole selection, and the link may be busy.
        $out = Invoke-BoundedAdb $Adb @('-s', "${control}:5555", 'shell', "echo $b64 | base64 -d | sh") ([Math]::Max($ConnectMs, 8000))
        $rows = @($out -split "`n" | Where-Object { $_.Trim() } |
                  ForEach-Object { $_.Trim().Split('|') })

        # Link classes in preference order, each identified by interface (= MAC):
        #   pc0/eth0/rndis0 = RNDIS ethernet MAC (both-side ethernet)
        #   wlan0           = phone Wi-Fi MAC
        #   bt-pan          = BNEP (last resort)
        #
        # PREFER THE FASTER ROUTE: measure the adbd round-trip latency on every
        # reachable candidate IP (across all classes) and pick the fastest.
        # The wired class only breaks near-ties (< 100 ms apart) -- so when
        # other work saturates the USB/ethernet link and its latency spikes,
        # the switch/Wi-Fi route wins, and the caller's monitor flips back to
        # the wired link the moment it frees up again.
        $classes = @(
            @{ Ifs = @('pc0', 'eth0', 'rndis0'); Seed = '192.168.8.181' },
            @{ Ifs = @('wlan0');               Seed = '192.168.8.185' },
            @{ Ifs = @('bt-pan');              Seed = '192.168.44.1' }
        )
        $measured = @()
        $tried = 0
        for ($idx = 0; $idx -lt $classes.Count; $idx++) {
            $cls = $classes[$idx]
            # Candidate IPs for THIS class, most-likely-correct first:
            #   (a) the live IP currently on this class's up interface(s)
            #   (b) remembered IPs (may have moved onto this class)
            #   (c) the class seed
            $live = @()
            foreach ($r in $rows) {
                if ($r.Count -lt 5) { continue }
                if ($r[0] -notin $cls.Ifs) { continue }
                $up = ($r[3] -eq '1') -or ($r[4] -eq 'up')
                if ($up -and $r[2]) { $live += $r[2] }
            }
            $order = @(($live + $remembered + @($cls.Seed)) | Select-Object -Unique)
            $classTried = 0
            foreach ($ip in $order) {
                if (-not $ip) { continue }
                if ($tried -ge 5 -or $classTried -ge 3) { break }
                $tried++; $classTried++
                $tgt = "${ip}:5555"
                $null = Invoke-BoundedAdb $Adb @('connect', $tgt) $ConnectMs
                if (-not (Test-TcpPort $ip 5555 900)) { continue }
                $lat = Measure-AdbLatency $Adb $tgt
                if ($lat -lt 0) { continue }
                $measured += [pscustomobject]@{ Serial = $tgt; Latency = $lat; Rank = $idx }
            }
        }
        if ($measured.Count) {
            # Fastest route wins; wired (lower rank) breaks ties within 100 ms.
            $best = $measured | Sort-Object @{E = { [math]::Floor($_.Latency / 100) } }, @{E = { $_.Rank } } |
                    Select-Object -First 1
            return $best.Serial
        }

        # No latency measured (authorized but too slow to echo): fall back to
        # strict class order so the wired link still wins on a clean start.
        for ($idx = 0; $idx -lt $classes.Count; $idx++) {
            $cls = $classes[$idx]
            foreach ($row in $rows) {
                $p = $row.Trim().Split('|')
                if ($p.Count -lt 5) { continue }
                if ($p[0] -notin $cls.Ifs) { continue }
                if (-not $p[2]) { continue }
                if ($p[3] -ne '1' -and $p[4] -ne 'up') { continue }
                $ip = $p[2]; $tgt = "${ip}:5555"
                $null = Invoke-BoundedAdb $Adb @('connect', $tgt) $ConnectMs
                if (Test-TcpPort $ip 5555 900) { return $tgt }
            }
        }
    }

    # 3) fallback: the control channel (reachable by construction moments ago),
    #    then remembered/seed IPs, then the preferred wired seed. The function
    #    NEVER returns an empty string.
    if ($control -and (Test-TcpPort $control 5555 900)) { return "${control}:5555" }
    foreach ($s in @(($remembered + $seedIps) | Select-Object -Unique)) {
        if (Test-TcpPort $s 5555 900) { return "${s}:5555" }
    }
    return "${seedIps[0]}:5555"
}
