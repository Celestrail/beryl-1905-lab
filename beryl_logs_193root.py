"""Bounded re-check: (A) Beryl i1905d/gl-mesh for 193-family + WSC/adopt lines,
(B) 193's root/claim target fields (zerotouch onb status + mesh root) to find what to re-point at Beryl/195."""
import os, sys, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

# A) Beryl logs (remote Linux shell - 2>/dev/null + tail are fine there)
b = BerylSSH()
rc, out, _ = b.run(
    "echo '== i1905d 193-family (last 18) =='; "
    "grep -aE 'src: (ac:8f:a9:fa:82|e6:1f:2b:d1)' /var/log/i1905d.log 2>/dev/null | tail -18; "
    "echo; echo '== i1905d WSC/adopt/onboard (last 8) =='; "
    "grep -aiE 'AP_AUTOCONFIG|WSC|adopt|onboard|confirm' /var/log/i1905d.log 2>/dev/null | tail -8; "
    "echo; echo '== gl-mesh scan/adopt (last 12) =='; "
    "tail -n 40 /var/log/gl-mesh 2>/dev/null | grep -aiE 'scan|adopt|confirm|WSC|onboard|node_add|join' | tail -12",
    timeout=30)
print("========== BERYL LOGS ==========")
print(out or "(empty)")
b.close()

# B) 193 root/claim fields
print("\n========== 193 @ 192.168.8.193 (root/claim target fields) ==========")
n = Beacon2("192.168.8.193", "admin", "__NOKIA_UI_PASS__")
print("login:", "OK" if n.login() else "FAIL")
if n.login():
    for path in ("whw_zerotouchonb_status_app.cgi?gmode=get",
                 "whw_zerotouchonb_status_app.cgi?gmode=poll",
                 "whw_mesh_status_app.cgi",
                 "whw_gatewayrdy_status_app.cgi"):
        try:
            r = n.get(path)
            print("\n-- %s\n%s" % (path, json.dumps(r)[:500]))
        except Exception as e:
            print("\n-- %s ERR %s" % (path, str(e)[:70]))
    # 193 root_info / is_rgwSerialNo already known; show full mesh_status keys of interest
    try:
        ms = n.get("mesh_status_web_app.cgi")
        print("\n-- mesh_status keys:", [k for k in ms.keys() if ms.get(k) not in (None, "", [])])
        print("is_rgwSerialNo:", json.dumps(ms.get("is_rgwSerialNo")))
        print("root_info:", json.dumps(ms.get("root_info")))
    except Exception as e:
        print("mesh_status ERR", str(e)[:70])
print("\nDONE")

