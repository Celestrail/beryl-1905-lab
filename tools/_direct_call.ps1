$root = 'E:\backup-j-drive-20261126\novel-writing'
. (Join-Path $root 'tools\phone_route.ps1')
$r = Get-PhoneAdbTarget
"null?   : {0}" -f ($null -eq $r)
"emptystr? : {0}" -f ([string]::IsNullOrEmpty($r))
"type    : {0}" -f ($r.GetType().FullName)
"length  : {0}" -f ($r.Length)
"value   : <{0}>" -f $r
# Also: what does Find-PhoneAdb give us, and does Test-TcpPort see .44.1 / .181?
$adb = Find-PhoneAdb
"adb = {0}" -f $adb
"tcp .44.1 = {0}" -f (Test-TcpPort '192.168.44.1' 5555 900)
"tcp .181  = {0}" -f (Test-TcpPort '192.168.8.181' 5555 900)
"tcp .185  = {0}" -f (Test-TcpPort '192.168.8.185' 5555 900)
