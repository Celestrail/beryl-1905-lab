"""Direct probe of 193's web mgmt + DHCP state now (from PC side, since PC is cabled into 193).
   Bounded. 195 untouched.
"""
import os, sys, json
import requests, urllib3
urllib3.disable_warnings()
PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
from nokia_beacon2 import Beacon2  # noqa

# 1) Is 193's web mgmt back on 192.168.8.193 (or a new lease address)?
for host in ["192.168.8.193", "192.168.8.194", "192.168.8.197", "192.168.8.198"]:
    try:
        r = requests.get("https://%s:443/main_web_app.cgi" % host, timeout=3, verify=False)
        print("%s:443 -> HTTP %s" % (host, r.status_code))
        if r.status_code == 200:
            n = Beacon2(host, "admin", PASS)
            n.login()
            if n.sid:
                wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode")
                ms = n.get("mesh_status_web_app.cgi")
                print("   login OK sid=%s" % n.sid[:8])
                print("   workMode:", json.dumps(wm))
                print("   mesh root:", json.dumps(ms.get("root_info"))[:200] if isinstance(ms, dict) else ms)
                print("   >> 193 reachable at", host)
                break
            else:
                print("   login FAILED (mgmt up but wrong creds / wiped)")
    except Exception as e:  # noqa: BLE001
        print("%s:443 -> %s" % (host, type(e).__name__))

# 2) Confirm from Beryl: has 193 finally taken a lease? agent count?
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa
b = BerylSSH()
rc, out, err = b.run(
    "ip -o neigh 2>/dev/null | grep -i 'MAC_17'; "
    "echo ---dhcp---; logread 2>/dev/null | grep -iE 'ac:8f:a9' | tail -5; "
    "echo ---agents---; /opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -oE 'Agents connected. : [0-9]+'; "
    "echo ---d3---; /opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | awk '/Device\\[3\\]/{f=1} f{print} /Device\\[4\\]/{f=0}' | head -8",
    timeout=40)
print("==== Beryl view ====")
print(out)
b.close()


