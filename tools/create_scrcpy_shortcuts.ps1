$ErrorActionPreference = 'Stop'

$launcher = '__NOVEL_DIR__\tools\start_scrcpy_dex_input.ps1'
$stop     = '__NOVEL_DIR__\tools\start_scrcpy_dex_input.ps1'

# Start Menu (this user) — two shortcuts: Start and Stop DeX input relay
$startMenu = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs"
New-Item -ItemType Directory -Force -Path $startMenu | Out-Null

$wshShell = New-Object -ComObject WScript.Shell

function Add-Shortcut([string]$Name, [string]$Target, [string]$Args, [string]$WorkDir, [string]$Icon) {
    $wshShell = New-Object -ComObject WScript.Shell
    $path = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\$Name.lnk"
    $sc = $wshShell.CreateShortcut($path)
    $sc.TargetPath = $Target
    $sc.Arguments  = $Args
    $sc.WorkingDirectory = $WorkDir
    $sc.IconLocation = $Icon
    $sc.Description = $Name
    $sc.Save()
    Write-Host "Created: $path"
}

$ps = 'powershell.exe'
Add-Shortcut 'DeX Scrcpy Start'  $ps "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$launcher`"" "" $launcher ''  ''
Add-Shortcut 'DeX Scrcpy Stop'   $ps "-NoProfile -ExecutionPolicy Bypass -File `"$stop`" -Stop"        "" $launcher ''  ''
Add-Shortcut 'DeX Scrcpy CheckKeyboard' $ps "-NoProfile -ExecutionPolicy Bypass -File `"$stop`" -CheckKeyboard" "" $launcher ''  ''

Write-Host "`nStart menu entries created under:"
Write-Host "  $startMenu"
Write-Host "`nVerify:"
Get-ChildItem $startMenu -Filter 'DeX Scrcpy*.lnk' | Select-Object Name | Format-Table -AutoSize

