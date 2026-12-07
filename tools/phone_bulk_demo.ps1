# phone_bulk_demo.ps1 - prove multi-link LOCAL sum on PC<->phone.
# Creates a file on the phone, times a single-endpoint pull vs a
# parallel pull over ALL alive endpoints (one transfer per physical link),
# and reports the aggregate throughput delta.
. (Join-Path $PSScriptRoot 'phone_pool.ps1')

$Adb = "C:\Users\__USER__\AppData\Local\Microsoft\WinGet\Packages\Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe\scrcpy-win64-v5.0.1\adb.exe"
$MB   = 64                 # file size on the phone
$Remote = "/sdcard/_bulk_demo.bin"
$Root = "C:\_bulkdemo"

# measure once; retry a couple times (transient BNEP/LAN drops happen) before giving up
$pool = $null; $alive = @()
for ($attempt = 1; $attempt -le 3; $attempt++) {
    try { $pool = Get-PhoneEndpointPool; $alive = @($pool | Where-Object Alive) }
    catch { $pool = $null; $alive = @() }
    if ($alive.Count -ge 2) { break }
    if ($attempt -lt 3) { Start-Sleep -Seconds 2 }
}
if ($alive.Count -lt 2) { Write-Host "Need >=2 alive legs (got $($alive.Count)). Retry when links are up."; exit 1 }
$best = @($alive | Where-Object { $_.Class -ne 'bt-pan' }) | Select-Object -First 1
if (-not $best) { $best = $alive | Sort-Object AvgMs | Select-Object -First 1 }
$bestSerial = $best.Endpoint
Write-Host ("Alive legs: " + (($alive | ForEach-Object { $_.Endpoint }) -join '  '))
Write-Host ("Latency pin (scrcpy/adb): " + $bestSerial + "  [avg $($best.AvgMs)ms]")
Write-Host ""

# 1) make the file on the phone
& $Adb -s $bestSerial shell "dd if=/dev/zero of=$Remote bs=1M count=$MB 2>/dev/null; ls -l $Remote" | Out-Null

function Measure-Pull([string]$Serial, [string]$Dest) {
    New-Item -ItemType Directory -Force -Path $Dest | Out-Null
    $sw = [Diagnostics.Stopwatch]::StartNew()
    & $Adb -s $Serial pull $Remote $Dest 2>&1 | Out-Null
    $sw.Stop()
    $bytes = [long]0
    $files = Get-ChildItem -Path $Dest -File -ErrorAction SilentlyContinue
    if ($files) { $bytes = ($files | Measure-Object Length -Sum).Sum }
    $secs = [math]::Max($sw.TotalSeconds, 0.001)
    [pscustomobject]@{
        Serial = $Serial
        Sec    = [math]::Round($sw.TotalSeconds, 2)
        MB     = [math]::Round($bytes / 1MB, 1)
        MBps   = [math]::Round($bytes / 1MB / $secs, 1)
    }
}

# 2) single-endpoint pull (the "one link" baseline)
$single = Measure-Pull -Serial $bestSerial -Dest (Join-Path $Root "single")

# 3) parallel pull over every alive leg (one transfer per physical link, concurrent)
$procs = @()
foreach ($leg in $alive) {
    $dest = Join-Path $Root ("par_" + ($leg.Endpoint -replace ':', '_'))
    New-Item -ItemType Directory -Force -Path $dest | Out-Null
    $procs += Start-Process -FilePath $Adb -ArgumentList @("-s", $leg.Endpoint, "pull", $Remote, $dest) -PassThru
}
$sw = [Diagnostics.Stopwatch]::StartNew()
foreach ($p in $procs) { if (-not $p.WaitForExit(120000)) { Write-Host ("leg {0} did not finish in 120s" -f $p.StartInfo.Arguments) } }
$sw.Stop()
$total = [long]0
foreach ($leg in $alive) {
    $d = Join-Path $Root ("par_" + ($leg.Endpoint -replace ':', '_'))
    $f = Get-ChildItem -Path $d -File -ErrorAction SilentlyContinue
    if ($f) { $total += ($f | Measure-Object Length -Sum).Sum }
}
$secs = [math]::Max($sw.TotalSeconds, 0.001)
$parallel = [pscustomobject]@{
    Serial = ($alive.Endpoint -join ', ')
    Sec    = [math]::Round($sw.TotalSeconds, 2)
    MB     = [math]::Round($total / 1MB, 1)
    MBps   = [math]::Round($total / 1MB / $secs, 1)
}

# 4) report
Write-Host "RESULT"
$single | Format-Table -AutoSize
Write-Host ("parallel({0} legs, concurrent):" -f $alive.Count)
$parallel | Format-Table -AutoSize
Write-Host ("Single-link: {0} MB/s   Parallel {1}-link aggregate: {2} MB/s   (x{3})" -f $single.MBps, $alive.Count, $parallel.MBps, [math]::Round($parallel.MBps / [math]::Max($single.MBps, 0.001), 2))

# 5) cleanup
& $Adb -s $bestSerial shell "rm -f $Remote" 2>$null | Out-Null
Remove-Item -Recurse -Force $Root -ErrorAction SilentlyContinue
Write-Host "cleaned up (phone file + local demo dirs)"

