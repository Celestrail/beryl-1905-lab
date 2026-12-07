"""Single compact sample: Beryl agent count + son_nodes + regression + 193 state."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa
from nokia_beacon2 import Beacon2  # noqa

try:
    b = BerylSSH()
except Exception as e:  # noqa: BLE001
    print("BERYL SSH UNREACHABLE (expected if PC path through beacon still up):", e)
    sys.exit(0)

def run(name, cmd, to=35):
    rc, out, err = b.run(cmd, timeout=to)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out[:1400] if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:200])
    print()

run("agents", "/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>&1")
run("son_nodes", "ubus call gl-mesh topology 2>/dev/null | python3 -c \"import sys,json; d=json.load(sys.stdin); [print(s.get('hostname'),s.get('mac'),'online=',s.get('online'),'ip=',s.get('ip')) for s in d.get('son_nodes',[])] or print('no-son')\" 2>/dev/null || echo parse-failed")
run("regress", "ping -c1 -W1 192.168.8.195 >/dev/null 2>&1 && echo 195-OK || echo 195-x; ping -c1 -W1 192.168.8.193 >/dev/null 2>&1 && echo 193-OK || echo 193-x; ping -c1 -W2 1.1.1.1 >/dev/null 2>&1 && echo INET-OK || echo INET-X")

# Did 193 come back configured, or is it in factory/unconfigured state?
try:
    n = Beacon2("192.168.8.193", "admin", os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__"))
    r = n.login()
    print("==== 193 login ====")
    print(json.dumps(r)[:300] if r else "(no login)")
    if n.sid:
        wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode")
        print("workMode:", json.dumps(wm))
        ms = n.get("mesh_status_web_app.cgi")
        print("mesh root:", json.dumps(ms.get("root_info"))[:200] if isinstance(ms, dict) else ms)
        print("193 is CONFIGURED/online with admin creds")
    else:
        print("193 admin login FAILED -> likely wiped to factory state (default creds / unconfigured)")
except Exception as e:  # noqa: BLE001
    print("193 probe ERROR (maybe still rebooting or off our path):", type(e).__name__, str(e)[:150])

b.close()

