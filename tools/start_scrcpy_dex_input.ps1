param(
    [string]$PhoneSerial = '',
    [switch]$Stop,
    [switch]$CheckKeyboard,
    [switch]$StartOnly
)

$ErrorActionPreference = 'Continue'
$ToolsDir   = Split-Path -Parent $MyInvocation.MyCommand.Path
$debugLog = "$env:TEMP\scrcpy_debug_$PID.log"

function Write-Log {
    param([string]$Msg)
    $timestamp = Get-Date -Format 'HH:mm:ss.fff'
    "[$timestamp] $Msg" | Out-File -FilePath $debugLog -Append
}

Write-Log "=== START SCRIPT ==="
Write-Log "ToolsDir: $ToolsDir"
Write-Log "LOCALAPPDATA: $env:LOCALAPPDATA"
Write-Log "APPDATA: $env:APPDATA"
Write-Log "USERPROFILE: $env:USERPROFILE"

# Check for existing scrcpy instances
$existing = @(Get-CimInstance Win32_Process -Filter "Name='scrcpy.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match '--display-id=2' })
if ($existing) {
    Write-Log "SCRCpy already running (PID $($existing[0].ProcessId))"
    Write-Host "DeX scrcpy relay already running (PID $($existing[0].ProcessId))."
    exit 0
}

# Resolve ADB from winget package dir
$adb = $null
$wingetAdbDir = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe'
if (Test-Path -LiteralPath $wingetAdbDir) {
    Write-Log "Checking winget ADB dir: $wingetAdbDir"
    $found = Get-ChildItem -Path $wingetAdbDir -Recurse -Filter 'adb.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($found) { $adb = $found.FullName }
}
if (-not $adb) {
    Write-Log "ERROR: adb.exe not found in winget dir"
    exit 1
}
Write-Log "Resolved adb: $adb"

# Resolve scrcpy from winget package dir  
$scrcpy = $null
$wingetScrcpyDir = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages'
if (Test-Path -LiteralPath $wingetScrcpyDir) {
    Write-Log "Checking winget scrcpy dir: $wingetScrcpyDir"
    $pkg = Get-ChildItem -Path $wingetScrcpyDir -Filter 'Genymobile.scrcpy_*' -Directory -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($pkg) {
        Write-Log "Found scrcpy package: $($pkg.FullName)"
        $exe = Get-ChildItem -Path $pkg.FullName -Recurse -Filter 'scrcpy.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($exe) { $scrcpy = $exe.FullName }
    }
}
if (-not $scrcpy) {
    Write-Log "ERROR: scrcpy.exe not found in winget dir"
    exit 1
}
Write-Log "Resolved scrcpy: $scrcpy"

# Stop mode
if ($Stop) {
    Write-Log "Stop mode requested"
    $existing | ForEach-Object { 
        Write-Log "Stopping scrcpy PID $($_.ProcessId)"
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue 
    }
    Write-Host "Stopped."
    exit 0
}

# Route-aware phone target: pick by the phone's LIVE LINK STATE (wired pc0 >
# phone Wi-Fi wlan0 > Bluetooth PAN), not by IP. The IP names the device, not
# the route -- with the phone's Wi-Fi up, .181 can be a switch/Wi-Fi route. The
# shared resolver re-reads each interface's live IP (survives router IP jumps)
# and always prefers the wired pc0 link, reverting to it the moment it is back
# online. Fallback keeps a hardcoded seed so a resolver failure never blocks.
$phoneSerial = $null
try {
    $PhonePoolQuiet = $true   # we only want the functions, not the POOL banner
    . (Join-Path $ToolsDir 'phone_pool.ps1')
    $t = Get-LivePhoneTarget
    $phoneSerial = $t.Endpoint
    $src = 'source=' + $t.Source
    if ($t.Stale) { $src += ' [stale->measured]' }
    Write-Log "Live multi-WAN phone target: $phoneSerial [${t.Class}] $($t.AvgMs)ms $src"
} catch {
    Write-Log "phone_pool resolver failed: $_ (falling back to seeds)"
}
if (-not $phoneSerial) {
    foreach ($tgt in @('192.168.8.181:5555', '192.168.8.185:5555', '192.168.44.1:5555')) {
        try {
            & $adb connect $tgt 2>&1 | Out-Null
            Start-Sleep -Seconds 1
            $devices = @(& $adb devices -l)
            if ($devices | Where-Object { $_ -match "^$([regex]::Escape($tgt))\s+device\b" }) {
                $phoneSerial = $tgt
                Write-Log "Fallback: phone reachable at $tgt"
                break
            }
        } catch { Write-Log "fallback connect to $tgt failed: $_" }
    }
}
if (-not $phoneSerial) {
    Write-Log "ERROR: Phone not reachable via route-aware resolver or fallback seeds"
    exit 1
}
$ser = $phoneSerial

# Start scrcpy with explicit paths
Write-Log "Starting scrcpy..."
try {
    $proc = Start-Process -FilePath $scrcpy `
        -ArgumentList @(
            '-s', $phoneSerial,
            '--display-id=2', '--max-size=1920', '--no-audio',
            '--keyboard=uhid', '--mouse=uhid',
            '--shortcut-mod=rctrl',
            '--window-title=DeX-UHID-Relay',
            '--fullscreen'
        ) -PassThru -WindowStyle Normal
    
    Write-Log "scrcpy started (PID $($proc.Id))"
    Write-Host "Starting DeX relay (display 2) - PID $($proc.Id)..."
    Write-Host "Done. F1 switches focus."
} catch {
    Write-Log "ERROR starting scrcpy: $_"
    exit 1
}
