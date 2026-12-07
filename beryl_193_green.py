"""193 back-green check: did it return to self-ROOT, or is it searching?
 - Beryl: leases/neigh for ac:8f:a9 (is it on 8.x L2 now?)
 - Beryl i1905d: ANY 193 1905 frames (0x0007 search?)
 - 193 UI: workMode + root_info (OnboardStatus ROOT = self-root again) + beacon table"""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

b = BerylSSH()
rc,out,_ = b.run("cat /tmp/dhcp.leases 2>/dev/null | grep -i 'ac:8f:a9' || echo NO-193-LEASE", timeout=15)
print("Beryl 193 leases:", out.strip())
rc,out,_ = b.run("ip neigh | grep -i '8f:a9' || echo NO-NEIGH", timeout=15)
print("Beryl 193 neigh:", out.strip())
rc,out,_ = b.run("grep -a -iE 'ac:8f:a9' /var/log/i1905d.log | tail -8", timeout=15)
print("i1905d 193 frames:", out.strip() or "(ZERO - 193 not speaking 1905 to Beryl)")
rc,out,_ = b.run("grep -ac -iE 'ac:8f:a9' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)
print("i1905d 193 frame count:", out.strip())
b.close()

print("\n--- 193 UI ---")
found = False
for h in ["192.168.8.193","192.168.8.199","192.168.18.1"]:
    n = Beacon2(h,"admin",P)
    try:
        if n.login():
            wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
            ms = n.get("mesh_status_web_app.cgi")
            print("UI at %s:" % h)
            print("  workMode:", wm)
            print("  root_info:", json.dumps(ms.get("root_info")))
            print("  is_rgwSerialNo:", json.dumps(ms.get("is_rgwSerialNo")))
            bd = ms.get("beacon_detail") or []
            for e in bd:
                print("  beacon:", json.dumps(e))
            found = True
            break
    except Exception:
        pass
if not found:
    print("193 UI unreachable (mgmt suppressed = possibly mid-join or self-ROOT with no LAN)")
print("DONE")

