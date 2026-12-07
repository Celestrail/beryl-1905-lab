"""READ-ONLY cabling confirmation: which Beryl port carries 195 (MAC_26 fronthail / b3:81 root)?
- swconfig port->MAC map (if managed DSA)
- which bridge each 195 MAC is on (br-lan = LAN, or is it eth1?)
- eth1 link state + what's attached
- i1905d monitored ifaces (from the log's ifname field)
- iw station: is 195 fronthail associated to any Beryl BSS?
Gives the precise 'plug 195 into eth1' or 'associate to BSS' instruction."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
def q(c, t=40):
    b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()

print("== 195 MAC -> Beryl interface ==")
print(q("ip neigh 2>/dev/null | grep -ai 'e0:1f:2b' | head -6"))
print("br-lan members:", q("bridge link show 2>/dev/null | grep -ai 'br-lan' | head -8"))
print("== eth1 (i1905d wired-backhaul) state ==")
print(q("ethtool eth1 2>/dev/null | grep -aiE 'Link|Speed' ; ip -o link show eth1 2>/dev/null | tr ' ' '\\n' | grep -ai 'state' ; echo '--- eth1 arp ---'; ip neigh 2>/dev/null | grep -ai 'dev eth1' | head"))
print("== swconfig port map (if managed) ==")
for p in range(1,9):
    info = q("swconfig dev switch0 port %d info 2>/dev/null | tr '\\n' ' '" % p, t=10)
    if "e0:1f:2b" in info.lower():
        print("PORT %d CARRIES 195: %s" % (p, info[:120]))
print("== i1905d monitored ifaces (from log ifname) ==")
print(q("grep -aoE 'ifname: [a-z0-9]+' /var/log/i1905d.log | sort | uniq -c | sort -rn"))
print("== is 195 fronthail associated to any Beryl BSS? ==")
print(q("iw station 2>/dev/null | grep -aB3 'e0:1f:2b' | head -12") or "(no 195 station on any BSS)")
print("== Beryl backhaul BSS (what 195 could associate to) ==")
for r in ["ra0","rax0","rax3"]:
    print(q("iw dev %s scan 2>/dev/null | grep -aiE 'SSID: ' | head -3 | tr '\\n' ' '" % r, t=10).strip())
print("DONE-CABLE")

