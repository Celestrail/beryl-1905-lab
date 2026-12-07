param(
    [string]$DriveLetter = 'S',
    [string]$ShareName = 'PCDrive',
    [string]$PhoneAddress = '192.168.8.181',  # both-side ethernet (preferred; always revert here)
    [string]$WifiAddress  = '192.168.8.185',  # phone Wi-Fi IP (wlan0) -- eth/wifi-to-wifi fallback
    [string]$PanAddress   = '192.168.44.1'     # Bluetooth-PAN BNEP -- last resort (phone Wi-Fi off)
)

$ErrorActionPreference = 'Continue'
$drive = $DriveLetter.TrimEnd(':')
$adb = 'C:\Program Files\ADB\platform-tools\adb.exe'
if (-not (Test-Path -LiteralPath $adb)) { $adb = (Get-Command adb.exe -ErrorAction SilentlyContinue).Source }
$logDir = Join-Path $env:LOCALAPPDATA 'SamsungPCDrive'
$log = Join-Path $logDir 'samba-repair.log'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

function Log([string]$Message) {
    $line = "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] $Message"
    Add-Content -LiteralPath $log -Value $line
    Write-Host $Message
}
function Test-Port([string]$HostName, [int]$Port) {
    $client = $null
    try {
        $client = [Net.Sockets.TcpClient]::new()
        $task = $client.ConnectAsync($HostName, $Port)
        if (-not $task.Wait(1500)) { return $false }
        return $client.Connected
    } catch { return $false }
    finally { if ($client) { $client.Dispose() } }
}
function Test-Share([string]$Root) {
    try { return [bool](Test-Path -LiteralPath $Root) } catch { return $false }
}

# Route-aware resolution: pick the phone IP by LIVE LINK STATE (wired pc0 > phone
# Wi-Fi wlan0 > Bluetooth PAN), not by probing .181/.185/.44.1 blindly. The IP
# names the device, not the route, so a blind "first reachable" chain can silently
# grab the Wi-Fi route while the wired link is up. phone_route.ps1 re-reads each
# interface's live IP (survives router IP jumps) and always prefers the wired pc0
# link, reverting to it the moment it is back online. On any resolver failure we
# fall back to the param seeds in the old priority order.
$activeAddr = $null
try {
    $PhonePoolQuiet = $true
    . (Join-Path $PSScriptRoot 'phone_pool.ps1')
    $live = Get-LivePhoneTarget
    $activeAddr = $live.Ip
    $staleNote = ''
    if ($live.Stale) { $staleNote = ' [stale->measured]' }
    Log "Live multi-WAN phone: $activeAddr [$($live.Class)] source=$($live.Source)$staleNote"
} catch { Log "phone_pool resolver failed: $_ (using seed fallback)" }
if (-not $activeAddr) {
    foreach ($a in @($PhoneAddress, $WifiAddress, $PanAddress)) {
        try {
            $tcp = [Net.Sockets.TcpClient]::new()
            $ok  = $tcp.ConnectAsync($a, 5555).Wait(1500)
            if ($ok) { $activeAddr = $a; $tcp.Dispose(); break }
            $tcp.Dispose()
        } catch {}
    }
}
if (-not $activeAddr) { $activeAddr = $PhoneAddress }
try {
    Log "Samba S: repair starting (phone $activeAddr)"

    if (-not $adb -or -not (Test-Path -LiteralPath $adb)) { throw 'adb.exe not found.' }
    & $adb connect "${activeAddr}:5555" 2>&1 | ForEach-Object { Log "adb: $_" }
    $state = (& $adb -s "${activeAddr}:5555" get-state 2>$null) -join ''
    if ($LASTEXITCODE -ne 0 -or $state.Trim() -ne 'device') { throw "Phone not reachable over ADB at ${activeAddr}:5555." }
    Log "Phone over ADB: ${activeAddr}:5555"

    # self-healing phone-side SAMBA service (Magisk boot script; safe to re-run)
    & $adb -s "${activeAddr}:5555" shell "su -c 'sh /data/adb/service.d/samba-pcd.sh'" 2>&1 | ForEach-Object { Log "phone: $_" }

    if (-not (Test-Port $activeAddr 445)) { throw "SMB port 445 not reachable at $activeAddr (samba service down?)." }

    # store credentials once in Credential Manager; never log the password
    & cmdkey.exe "/add:$activeAddr" '/user:WORKGROUP\pcdrive' '/pass:pcdrive' 2>$null | Out-Null

    $root = "\\$activeAddr\$ShareName"
    Log "Mapping ${drive}: -> $root"
    & net.exe use "${drive}:" /delete /y 2>$null | Out-Null
    $out = & net.exe use "${drive}:" $root '/persistent:yes' '/user:WORKGROUP\pcdrive' 'pcdrive' 2>&1
    $out | ForEach-Object { Log $_ }

    Start-Sleep -Milliseconds 300
    if (Test-Share "${drive}:\") {
        Log "READY: ${drive}: connected to $root."
        exit 0
    }

    # second path: WScript.Network mapping (helps when net.exe session state is stuck)
    try {
        $wscript = New-Object -ComObject WScript.Network
        $wscript.MapNetworkDrive("${drive}:", $root, $true, 'WORKGROUP\pcdrive', 'pcdrive')
    } catch { Log "WScript fallback: $($_.Exception.Message)" }
    Start-Sleep -Milliseconds 300
    if (Test-Share "${drive}:\") {
        Log "READY: ${drive}: connected to $root (WScript path)."
        exit 0
    }

    throw "S: mapping failed for $root. See log: $log"
} catch {
    Log "FAILED: $($_.Exception.Message)"
    Write-Host "`nRepair failed. Details: $log" -ForegroundColor Red
    exit 1
}
