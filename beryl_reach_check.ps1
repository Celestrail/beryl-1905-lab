$ErrorActionPreference = 'SilentlyContinue'
$ip = '192.168.8.1'
Write-Host "Beryl $ip status:"
$icmp = Test-NetConnection $ip -Count 2 -WarningAction SilentlyContinue
Write-Host ("  ICMP reachable : {0}" -f $icmp.PingSucceeded)
foreach ($p in 80, 22, 3000) {
    $r = Test-NetConnection $ip -Port $p -WarningAction SilentlyContinue
    Write-Host ("  TCP port {0,-4}   : {1}" -f $p, $r.TcpTestSucceeded)
}
