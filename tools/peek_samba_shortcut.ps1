$sh = New-Object -ComObject WScript.Shell
$lnk = $sh.CreateShortcut('C:\Users\__USER__\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Codex Tools\Samsung Network Drive Repair.lnk')
Write-Host "Target:   $($lnk.TargetPath)"
Write-Host "Args:     $($lnk.Arguments)"
Write-Host "WorkDir:  $($lnk.WorkingDirectory)"

