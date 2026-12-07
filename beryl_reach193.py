"""Post-ethernet-disconnect: can 193 be reached/configured through Beryl alone now?"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

b = BerylSSH()
rc, out, err = b.run("ip -o neigh | grep -iE 'MAC_17'", timeout=15)
print("193 on br-lan:", out.strip() or "(gone)")
# any v4 neighbor for 193?
rc, out, err = b.run("ip -o -4 neigh | grep -iE 'ac:8f:a9'", timeout=15)
print("193 v4 lease:", out.strip() or "(no v4)")
b.close()

print("--- 193 mgmt probe (Beryl-side) ---")
for host in ["192.168.8.193", "192.168.8.1", "192.168.18.1", "192.168.8.194"]:
    try:
        n = Beacon2(host, "admin", os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__"))
        n.login()
        if n.sid:
            print("   %s -> login OK (workMode=%s)" % (host, n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")))
        else:
            print("   %s -> up but login failed" % host)
    except Exception:
        print("   %s -> unreachable" % host)


