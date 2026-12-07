"""Read-only phase 1: is 193 already in Beryl's mesh? Is 195 isolated from 193?"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa
from nokia_beacon2 import Beacon2  # noqa

b = BerylSSH()
def run(name, cmd, to=40):
    rc, out, err = b.run(cmd, timeout=to)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out[:2200] if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:300])
    print()

# 1) Beryl agent count + full topology son_nodes (who is a managed agent?)
run("agents", "/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>&1")
run("son_nodes", "ubus call gl-mesh topology 2>/dev/null | python3 -c \"import sys,json; d=json.load(sys.stdin); print(json.dumps(d.get('son_nodes',d.get('son_nodes',[])),indent=1))\" 2>/dev/null || echo 'parse-failed'")

# 2) All 1905 neighbors Beryl has learned (not just managed agents)
run("conn_map_all", "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>&1 | grep -E 'Device|mac:|LinkType|Agent|GW_MASTER'")

# 3) Is 193 (MAC_17) a learned 1905 neighbor / ARP present?
run("arp_193", "ip neigh 2>/dev/null | grep -iE 'ac:8f:a9|e0:1f:2b|e2:1f:2b' ")

# 4) 193 side: reachable + its role + workMode + its own mesh view (read-only)
n = Beacon2("192.168.8.193", "admin", os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__"))
try:
    n.login()
    wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode")
    print("==== 193 workMode ====")
    print(json.dumps(wm))
    print()
    hn = n.get("device_home_network_status_web_app.cgi")
    print("==== 193 home_network (Nokia mesh view) ====")
    print(json.dumps(hn)[:1500])
    print()
    ms = n.get("mesh_status_web_app.cgi")
    print("==== 193 mesh_status (registration DB) ====")
    print(json.dumps(ms)[:1500])
    print()
    # 195's own backhaul: is it via Beryl or via 193?
    lw = n.get("lan_ipv4_status_web_app.cgi")
    print("==== 193 lan_ipv4 (DHCP table, find 195) ====")
    t = json.dumps(lw)
    print(t[:1200])
except Exception as e:  # noqa: BLE001
    print("193 probe ERROR:", e)

b.close()


