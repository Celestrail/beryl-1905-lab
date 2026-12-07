"""pc_195link.py - PC-side only: what does Ethernet4 hold, is 18.1 reachable?
No Beryl mutation.
"""
import subprocess, socket, time

def pwsh(cmd, t=40):
    r = subprocess.run(["pwsh", "-NoProfile", "-Command", cmd], capture_output=True,
                       text=True, timeout=t)
    return (r.stdout + r.stderr).strip()

print("== [1] Ethernet4 current config ==")
print(pwsh("Get-NetIPAddress -InterfaceAlias 'Ethernet4' -ErrorAction SilentlyContinue | "
           "Format-Table -AutoSize | Out-String")[:800])
print(pwsh("(Get-NetAdapter -Name 'Ethernet4' -ErrorAction SilentlyContinue).Status")[:80])

print("\n== [2] all PC IPv4 addresses ==")
print(pwsh("Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.PrefixOrigin -ne 'Dhcp' -or $_.InterfaceAlias -match 'Ethernet|Wi-?Fi'} | "
           "Select InterfaceAlias,IPAddress | Format-Table -AutoSize | Out-String")[:900])

print("\n== [3] reachability: 8.1 (Beryl) vs 18.1 (195 OOB) ==")
for host in ("192.168.8.1", "192.168.18.1"):
    out = pwsh("ping -n 2 -w 1500 " + host + " | Select-String 'TTL' | Out-String", t=30)
    print("ping", host, "->", "OK" if "TTL" in out else "FAIL")
print("arp 18.1:", pwsh("arp -a 192.168.18.1")[:300])

print("\n== [4] ICS / DHCP state (who is serving 18.x if anyone) ==")
print(pwsh("Get-Service SharedAccess -ErrorAction SilentlyContinue | Select Status,Name | Out-String; "
           "Get-NetDHCPv4Server -ErrorAction SilentlyContinue | Out-String" , t=30)[:500])
print("\nDONE-PC195 (Ethernet4 addr + 18.1 reachability -> re-cable/ICS fix vs 195 power cycle)")
