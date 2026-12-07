"""Read-only: clean confirmation of managed-Nokia state + regression + stability."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()
def run(name, cmd, to=40):
    rc, out, err = b.run(cmd, timeout=to)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out[:2500] if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:300])
    print()

run("regression",
    "ping -c1 -W1 192.168.8.193 >/dev/null 2>&1 && echo 193-ALIVE || echo 193-DEAD; "
    "ping -c1 -W1 192.168.8.195 >/dev/null 2>&1 && echo 195-ALIVE || echo 195-DEAD; "
    "ping -c1 -W2 1.1.1.1 >/dev/null 2>&1 && echo INET-OK || echo INET-DEAD")

run("nokia_connmap", "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>&1 | grep -E 'Device|RADIO|VAP|bssid|ssid|mac:|Agent|GW'")

# stability: sample agent count twice, 5s apart
run("agents_t0", "/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>&1")
time.sleep(5)
run("agents_t5", "/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>&1")

# Does the Nokia now report itself as a Beryl-managed node? (its own mesh view)
# 195 is only UPnP (443 closed), so use the root 193's home_network view instead
run("beryl_topology", "ubus call gl-mesh topology 2>/dev/null | grep -E 'node_name|mac|father|online|model|connection|bml_name|hostname'")

b.close()
