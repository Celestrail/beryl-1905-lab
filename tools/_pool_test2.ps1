$PhonePoolQuiet = $true
. (Join-Path $PSScriptRoot 'phone_pool.ps1')
"`n=== PC roles (now via Get-NetAdapter) ==="
$r = Get-PcAdapterRoles
foreach ($k in $r.Keys) { "  $($k) = $($r[$k])" }
if ($r.Count -eq 0) { "  STILL EMPTY" }
"`n=== Pool (phone MAC-anchored, PC MAC as fallback) ==="
(Get-PhoneEndpointPool) | Format-Table Endpoint, Class, Iface, By, Alive, AvgMs -AutoSize | Out-String
