$ErrorActionPreference = 'Stop'
$sh = New-Object -ComObject WScript.Shell
$lnk = $sh.CreateShortcut('C:\Users\__USER__\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Codex Tools\Samsung Network Drive Repair.lnk')

$lnk.TargetPath         = 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe'
$lnk.Arguments          = '-NoProfile -ExecutionPolicy Bypass -File "__NOVEL_DIR__\manage_samsung_samba_drive.ps1" -EthernetOnly'
$lnk.WorkingDirectory   = '__NOVEL_DIR__'
$lnk.Description        = 'Map S: -> \\10.253.94.2\PCDrive over the dedicated Ethernet link (strict Ethernet-only mode).'
$lnk.Save()

# Verify
$sh2 = New-Object -ComObject WScript.Shell
$v = $sh2.CreateShortcut('C:\Users\__USER__\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Codex Tools\Samsung Network Drive Repair.lnk')
Write-Host "Target:  $($v.TargetPath)"
Write-Host "Args:    $($v.Arguments)"
Write-Host "WorkDir: $($v.WorkingDirectory)"

