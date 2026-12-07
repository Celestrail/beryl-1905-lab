import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
for n, c in [
    ("new_join_confirmed", "uci get gl-mesh.@base[0].new_join_confirmed 2>/dev/null || echo ABSENT"),
    ("njc backups", "ls /etc/config/gl-mesh.bak.njc.* 2>/dev/null || echo NONE"),
    ("onboard/enabled", "uci get gl-mesh.@base[0].onboard 2>/dev/null; uci get gl-mesh.@base[0].enabled 2>/dev/null"),
    ("prplmesh.onboarding", "uci get prplmesh.config.onboarding 2>/dev/null"),
    ("195 in conn_map", "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -c 'e0:1f:2b'"),
    ("all conn_map devices", "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -oE 'mac: [0-9a-f:]{17}'"),
    ("HB710 autoconfig count", "grep -a 'AP_AUTOCONFIGURATION' /var/log/i1905d.log | grep -c 'e1:5d' || echo 0"),
]:
    rc, out, err = b.run(c, timeout=30)
    print("[%s] %s" % (n, out.strip() or "(empty)"))
b.close()
print("DONE")
