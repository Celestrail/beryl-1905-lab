$ErrorActionPreference = 'Continue'
$interposer = '__NOVEL_DIR__\tools\dex_capture.py'
$codex = [Environment]::GetFolderPath('Programs') + '\Codex Tools'

# 1) Kill the interposer entirely
& python $interposer -stop 2>&1 | Out-Null

# 2) Remove the interposer Start Menu shortcuts
foreach ($n in @('DeX Capture.lnk','DeX Capture Stop.lnk')) {
    $p = Join-Path $codex $n
    if (Test-Path $p) { Remove-Item -LiteralPath $p; Write-Host "Removed shortcut: $n" }
    else { Write-Host "(not present) $n" }
}

# 3) Confirm scrcpy relay state
$relays = @(Get-CimInstance Win32_Process -Filter "Name='scrcpy.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match '--no-video' })
if ($relays) { $relays | ForEach-Object { Write-Host ("Running scrcpy PID " + $_.ProcessId) } }
else { Write-Host 'No scrcpy relay running' }

