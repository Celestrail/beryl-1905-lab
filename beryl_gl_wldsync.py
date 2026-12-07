"""beryl_gl_wldsync.py - name the [WLD-SYNC] query target + why it fails. 195 stays blocked.
 [1] gl-mesh log: WLD-SYNC / query / empty-response / agent-sync lines (the actual failures)
 [2] which ODL object carries 'Initialized'/'query_initialized'/'InitialSSIDSynced' (island wld+mesh ODLs)
 [3] does that object/property exist on ubus? (WiFi.* top objects + their get methods)
 [4] amx_get_dm / query_initialized strings in core.lua with surrounding context
 [5] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=90):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
I = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh"
IODL = "/opt/mtkmesh/island/opt/prplmesh/config/controller/odl"
BODL = "/etc/amx/wld"

print("== [1] gl-mesh log: WLD-SYNC / query failures ==")
print(R("grep -an 'WLD-SYNC\\|query\\|empty response\\|failed\\|Agent-sync\\|AGENT-SYNC' /var/log/gl-mesh 2>/dev/null | tail -20", t=40)[0])

print("\n== [2] ODL: which object defines Initialized / query_initialized / InitialSSIDSynced ==")
print(R("grep -rn 'query_initialized' " + IODL + " " + BODL + " 2>/dev/null | head; "
        "grep -rln 'InitialSSIDSynced\\|SSIDReady' " + IODL + " " + BODL + " 2>/dev/null | head; "
        "grep -rn 'Initialized' " + BODL + "/wld_ssid.odl " + BODL + "/wld_definitions.odl 2>/dev/null | head -6", t=50)[0])

print("\n== [3] top-level WiFi.* objects + do they answer get/info? ==")
print(R("ubus list 2>/dev/null | grep -a '^WiFi' | grep -av 'AssociatedDevice\\|APMLD\\|AccessPoint\\.' | head -12", t=40)[0])
for obj in ("WiFi", "WiFi.SSID", "WiFi.Device"):
    print(obj, "get ->", R("timeout 10 ubus call " + obj + " get 2>&1 | head -5", t=20)[0].strip()[:200].replace("\n", " | "))

print("\n== [4] core.lua context around WLD-SYNC / query_initialized / amx_get_dm paths ==")
print(R("strings -a " + I + "/core.lua 2>/dev/null | grep -anB1 -A3 'WLD-SYNC\\|query_initialized\\|amx_get_dm' | head -40", t=50)[0])
print(R("strings -a " + I + "/mesh-utils.lua 2>/dev/null | grep -anB2 -A4 'get_main_wifi_status\\|wld_initialized' | head -30", t=50)[0])

print("\n== [5] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-WLDSYNC (names the failing DM query: object/property/method -> the exact ODL/alias gap to close)")
b.close()
