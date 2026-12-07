$ErrorActionPreference = 'Stop'
$toolsDir = '__NOVEL_DIR__\tools'
$launcher = Join-Path $toolsDir 'start_scrcpy_dex_input.ps1'
$relayPy  = Join-Path $toolsDir 'dex_f1_relay.py'
$codex    = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Codex Tools"
$sh = New-Object -ComObject WScript.Shell

# 1) Syntax-check both
python -c "import py_compile; py_compile.compile(r'$relayPy', doraise=True); print('F1 RELAY SYNTAX OK')"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $toolsDir 'check_launcher_syntax.ps1')

# 2) Update the Start Menu shortcuts to Option A
function New-Shortcut($Name, $Target, $Args_, $Desc) {
    $path = Join-Path $codex "$Name.lnk"
    $sc = $sh.CreateShortcut($path)
    $sc.TargetPath       = $Target
    $sc.Arguments        = $Args_
    $sc.WorkingDirectory = $toolsDir
    $sc.Description      = $Desc
    $sc.Save()
    Write-Host "  $Name.lnk"
}

Write-Host "`n=== Updating Codex Tools shortcuts (Option A) ==="
# Start: starts scrcpy + F1 toggle together (no focus-watchdog).
New-Shortcut 'DeX Scrcpy Start' 'powershell.exe' "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$launcher`"" 'Starts the scrcpy UHID relay + F1 toggle. Press F1 to start, F1 to stop.'
# Stop: tears both down.
New-Shortcut 'DeX Scrcpy Stop' 'powershell.exe' "-NoProfile -ExecutionPolicy Bypass -File `"$launcher`" -Stop" 'Tears down the scrcpy UHID relay and the F1 toggle.'
# CheckKeyboard: one-time UHID layout fix.
New-Shortcut 'DeX Scrcpy CheckKeyboard' 'powershell.exe' "-NoProfile -ExecutionPolicy Bypass -File `"$launcher`" -CheckKeyboard" 'One-time: opens the phone physical-keyboard layout page to fix UHID key translation.'

# Remove the now-obsolete RelayOnly shortcut (focus-watchdog era).
$obsolete = Join-Path $codex 'DeX Scrcpy F1 Watchdog.lnk'
if (Test-Path $obsolete) { Remove-Item -LiteralPath $obsolete; Write-Host "  Removed obsolete DeX Scrcpy F1 Watchdog.lnk" }

# Remove the old interposer shortcuts if they reappeared.
foreach ($old in @('DeX Capture.lnk','DeX Capture Stop.lnk')) {
    $p = Join-Path $codex $old
    if (Test-Path $p) { Remove-Item -LiteralPath $p; Write-Host "  Removed $old" }
}

Write-Host "`n=== Current Codex Tools shortcuts ==="
Get-ChildItem $codex -Filter '*.lnk' | Select-Object -ExpandProperty Name | Sort-Object | ForEach-Object { Write-Host "  $_" }

