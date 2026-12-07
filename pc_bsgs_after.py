"""Post-blast state: did 193 latch the NOKIA-PC01 root, and did it speak 1905?
 - 193 UI: is_rgwSerialNo, root_info, PC entry BackhaulStatus/OnboardStatus
 - Beryl i1905d: any 193 serial/MAC lines, 0x0007/0x0008, backhaul markers
 - Beryl conn_map device count
"""
import os, sys, json
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
b = BerylSSH()
def r1(c, t=25):
    rc, o, e = b.run(c, t); return (o or "").strip()

n = Beacon2("192.168.8.193", "admin", P)
print("193 login:", "OK" if n.login() else "FAIL")
if n.login():
    st = n.get("mesh_status_web_app.cgi")
    print("is_rgw:", json.dumps(st.get("is_rgwSerialNo")))
    print("root_info:", json.dumps(st.get("root_info")))
    print("workMode:", st.get("workMode"))
    for e in (st.get("beacon_detail") or []):
        print("  beacon:", json.dumps(e)[:180])

print("\n=== Beryl i1905d re 193 (last 8) ===")
print(r1("grep -aiE 'B2B28282|ac8fa9fa8261' /var/log/i1905d.log 2>/dev/null | tail -8") or "(none - 193 has not emitted 1905 to Beryl)")
print("\n=== Beryl 0x0007/0x0008 last 6 ===")
print(r1("grep -aiE '0x0007|0x0008' /var/log/i1905d.log 2>/dev/null | tail -6"))
print("\n=== Beryl backhaul markers last 8 ===")
print(r1("grep -aiE 'backhaul|bsta|reconcile_wifi|restore backhaul' /var/log/i1905d.log 2>/dev/null | tail -8") or "(none)")
print("\n=== Beryl agent count + conn_map ===")
print(r1("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -o 'Agents connected[^}]*'"))
print(r1("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -E 'Device\\[|name:|LinkType' | head -14"))
print("DONE")

