"""DEFINITIVE mapping: for each beacon, serial / MAC / role / workMode / serving. Ends the 193-vs-195 confusion."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa
from nokia_beacon2 import Beacon2  # noqa

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
b = BerylSSH()

def run(cmd, timeout=30):
    rc, out, err = b.run(cmd, timeout=timeout)
    return out.strip()

print("=== Beryl-side: alive beacons on br-lan (IP <-> MAC <-> clients) ===")
print(run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -E 'Device\\[|ipv4|mac:|LinkType|RADIO\\[1\\]'"))
print()
print("=== Beryl DHCP leases for beacon MACs (who has a Beryl IP now) ===")
print(run("logread 2>/dev/null | grep -i 'dnsmasq-dhcp' | grep -iE 'ac:8f:a9|e0:1f:2b' | tail -6"))
print()

# Try both known IPs + a fresh mgmt sweep for the two beacons
print("=== per-beacon management read (serial / workMode / root) ===")
for host in ["192.168.8.193", "192.168.8.195", "192.168.8.196", "192.168.8.197", "192.168.8.198", "192.168.8.199"]:
    try:
        n = Beacon2(host, "admin", PASS)
        n.login()
        if not n.sid:
            print("  %-15s login-FAIL" % host)
            continue
        mi = n.get("main_web_app.cgi")
        wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode")
        ms = n.get("mesh_status_web_app.cgi")
        serial = mi.get("serialNumber") or mi.get("g_serialNumber") or mi.get("SerialNumber")
        print("  %-15s serial=%s workMode=%s root_info=%s" % (
            host, serial, wm.get("workMode"),
            json.dumps(ms.get("root_info"))[:90] if isinstance(ms, dict) else ms))
    except Exception as e:  # noqa: BLE001
        print("  %-15s unreachable (%s)" % (host, type(e).__name__))

b.close()

