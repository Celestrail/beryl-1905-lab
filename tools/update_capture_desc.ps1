$ErrorActionPreference = 'Stop'
$codex = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Codex Tools"
$sh    = New-Object -ComObject WScript.Shell

$lnk = $sh.CreateShortcut((Join-Path $codex 'DeX Capture.lnk'))
$lnk.Description = 'DeX Input Interposer — press F1 to toggle CAPTURE: ON = all PC keys/mouse go to phone (blocked on Windows), OFF = normal Windows. PRT SC still takes Windows screenshots as usual. Ctrl+Q (while ON) quits.'
$lnk.Save()

# Verify
$v = $sh.CreateShortcut((Join-Path $codex 'DeX Capture.lnk'))
Write-Host "Target:  $($v.TargetPath)"
Write-Host "Args:    $($v.Arguments)"
Write-Host "Desc:    $($v.Description)"
