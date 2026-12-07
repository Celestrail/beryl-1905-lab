cd 'E:\backup-j-drive-20261126\novel-writing\tools'
"=== RAW on-disk state (no ConvertFrom-Json culture conversion) ==="
Get-Content phone_livestate.json -Raw | Select-String -Pattern 'updated|Iface|Class' | ForEach-Object { "  " + $_.Line }

"`n=== Get-LivePhoneTarget end-to-end (the tools' seam) ==="
$PhonePoolQuiet = $true
. (Join-Path $PSScriptRoot 'phone_pool.ps1')
$t = Get-LivePhoneTarget
"  target=$($t.Endpoint) class=$($t.Class) iface=$($t.Iface) avg=$($t.AvgMs)ms source=$($t.Source) stale=$($t.Stale)"
if ($t.Source -eq 'livestate' -and -not $t.Stale) { "  PASS: pulled from the recycled monitor's live state" } else { "  WARN: fell back to measured" }
