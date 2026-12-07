"""Beryl-side check for wireless/dynamic backhaul capability:
 - gl-mesh + prplmesh UCI full dump (any backhaul / mesh / wireless-backhaul key)
 - i1905d config + source grep for 'backhaul'
 - i1905d.log: has 195 (MAC_24) ever changed backhaul / link type?
 - prplmesh status/conn_map linktype for each agent
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def r1(c, t=25):
    rc, out, err = b.run(c, t)
    return (out or "").strip()

print("=== gl-mesh UCI ===")
print(r1("uci show gl-mesh 2>/dev/null"))
print("\n=== prplmesh UCI ===")
print(r1("uci show prplmesh 2>/dev/null | head -60"))
print("\n=== grep backhaul in UCI ===")
print(r1("uci show 2>/dev/null | grep -iE 'backhaul|wireless_backhaul|dynamic' | head -30"))
print("\n=== i1905d source/config: backhaul ===")
print(r1("grep -riE 'backhaul' /usr/local/lib/lua/5.4/gl/mesh/ 2>/dev/null | head -20"))
print(r1("find /etc /etc/config -name '*i1905*' 2>/dev/null; i1905d -h 2>&1 | head -5"))
print("\n=== i1905d.log: link/backhaul type transitions for 195 ===")
print(r1("grep -iE 'backhaul|link_type|linktype|Ethernet|Wireless|wifi' /var/log/i1905d.log 2>/dev/null | grep -i 'e01f2bd1b381' | head -15"))
print("\n=== prplmesh status (linktype per device) ===")
print(r1("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | head -60"))
print("\nDONE")

