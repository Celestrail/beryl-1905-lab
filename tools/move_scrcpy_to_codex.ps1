$ErrorActionPreference = 'Stop'

# Source (loose in root) and destination (Codex Tools folder)
$root = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs"
$codex = Join-Path $root 'Codex Tools'
New-Item -ItemType Directory -Force -Path $codex | Out-Null

$items = @('DeX Scrcpy Start','DeX Scrcpy Stop','DeX Scrcpy CheckKeyboard')

foreach ($name in $items) {
    $src = Join-Path $root "$name.lnk"
    $dst = Join-Path $codex "$name.lnk"
    if (Test-Path -LiteralPath $dst) { Remove-Item -LiteralPath $dst -Force }
    if (Test-Path -LiteralPath $src) {
        Move-Item -LiteralPath $src -Destination $dst -Force
        Write-Host "Moved -> $dst" -ForegroundColor Green
    } else {
        # Recreate if the root copy was already gone
        $wsh = New-Object -ComObject WScript.Shell
        $launcher = '__NOVEL_DIR__\tools\start_scrcpy_dex_input.ps1'
        $ps = 'powershell.exe'
        switch ($name) {
            'DeX Scrcpy Start'         { $args = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$launcher`"" }
            'DeX Scrcpy Stop'          { $args = "-NoProfile -ExecutionPolicy Bypass -File `"$launcher`" -Stop" }
            'DeX Scrcpy CheckKeyboard' { $args = "-NoProfile -ExecutionPolicy Bypass -File `"$launcher`" -CheckKeyboard" }
        }
        $sc = $wsh.CreateShortcut($dst)
        $sc.TargetPath = $ps
        $sc.Arguments  = $args
        $sc.WorkingDirectory = '__NOVEL_DIR__\tools'
        $sc.Save()
        Write-Host "Recreated -> $dst" -ForegroundColor Yellow
    }
}

Write-Host "`n=== Codex Tools folder now contains ===" -ForegroundColor Cyan
Get-ChildItem $codex -Filter '*.lnk' | Select-Object Name, @{n='Target';e={(New-Object -ComObject WScript.Shell).CreateShortcut($_.FullName).TargetPath}} |
  Format-Table -AutoSize

Write-Host "=== Root should no longer have the 3 loose entries ===" -ForegroundColor Cyan
$leftover = Get-ChildItem $root -Filter 'DeX Scrcpy*.lnk' -ErrorAction SilentlyContinue
if ($leftover) { $leftover | Select-Object Name } else { Write-Host "Clean. No DeX Scrcpy*.lnk left in root." }

