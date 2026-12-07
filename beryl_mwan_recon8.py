"""READ-ONLY recon 8: read route_policy_func.sh + 99-vpn-client + stubby-vpn to learn
the EXACT rule schema (is via an uplink name or a tunnel id? what from_ options
exist?). Determines whether C can use route_policy or needs a firewall mark instead."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=60):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

print("## the consumer that parses route_policy rules")
q("cat /lib/functions/vpn_func/route_policy_func.sh 2>/dev/null | head -120", "route_policy_func.sh (first 120 lines)")
print("\n## grep how 'via' and from_type are consumed (valid values)")
q("grep -nE \"via|from_type|dst_|src_|port|tunnel|mark|device|process\" /lib/functions/vpn_func/route_policy_func.sh 2>/dev/null | head -60", "route_policy via/from_type usage")
print("\n## 99-vpn-client: how it maps a rule 'via' to a route")
q("grep -nE \"via|route|tunnel|ip route|fwmark|mark\" /etc/hotplug.d/iface/99-vpn-client 2>/dev/null | head -40", "99-vpn-client via mapping")
print("\n## is 'wan' a legal via? (list of valid via targets the code knows)")
q("grep -rnoE \"(novpn|wan|wwan|tethering|wgclient[0-9]*)\" /lib/functions/vpn_func/ 2>/dev/null | sort | uniq -c | sort -rn | head -20", "valid via token inventory")

b.close()
print("\nDONE (read-only recon 8)")
