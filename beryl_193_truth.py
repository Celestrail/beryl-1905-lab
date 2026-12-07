"""Ground truth after 193 -> AP_Bridge:
 1) Beryl i1905d: any ac:8f:a9 1905 frames NOW (fresh recount + last lines)
 2) Beryl: 193's current lease (8.x?) + neigh
 3) 193 UI at .193: full mesh_status (workMode, root_info, beacon_detail, is_rgwSerialNo)
    - is it electing a root / showing 'no root found'?
 4) Beryl i1905d: is BRELAY/relay on the iface 193 is cabled to? (which ifaces i1905d listens on)
"""
import os, sys, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")
b = BerylSSH()
rc,out,_ = b.run("grep -ac -iE 'ac:8f:a9' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)
print("193 1905 frames in i1905d now:", out.strip())
rc,out,_ = b.run("grep -a -iE 'ac:8f:a9' /var/log/i1905d.log | tail -6", timeout=15)
print("last 193 lines:", out.strip() or "(none)")
rc,out,_ = b.run("cat /tmp/dhcp.leases 2>/dev/null | grep -i 'ac:8f:a9' || echo NONE", timeout=15)
print("193 leases:", out.strip())
rc,out,_ = b.run("ip neigh | grep -i '8f:a9' || echo NO-NEIGH", timeout=15)
print("193 neigh:", out.strip())
rc,out,_ = b.run("cat /etc/i1905d.config 2>/dev/null | grep -iE 'iface|listen|rx' | head; grep -aiE 'i1905d' /etc/init.d/i1905d 2>/dev/null | head -4", timeout=20)
print("i1905d iface hints:", out.strip() or "(no config visible)")
b.close()

# 193 UI full mesh status
n = Beacon2("192.168.8.193", "admin", P)
if n.login():
    wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
    ms = n.get("mesh_status_web_app.cgi")
    print("\n==== 193 UI @.193 ====")
    print("workMode:", wm)
    print("root_info:", json.dumps(ms.get("root_info")))
    print("is_rgwSerialNo:", json.dumps(ms.get("is_rgwSerialNo")))
    print("beacon_detail:", json.dumps(ms.get("beacon_detail")))
    print("beaconEntries:", json.dumps(ms.get("beaconEntries")))
    print("has_bridge_wan:", ms.get("has_bridge_wan"))
    print("rrm_enable:", ms.get("rrm_enable"))
else:
    print("193 UI @.193 login failed")
print("DONE")

