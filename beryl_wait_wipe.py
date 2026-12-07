"""Wait for 193 to finish the factory-wipe reboot, then re-check UI (both mgmt IPs) + Beryl adoption."""
import sys, os, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

print("Waiting 180s for 193 factory-wipe reboot to finish...")
time.sleep(180)

def probe_ui(host):
    try:
        n = Beacon2(host, "admin", PASS)
        ok = n.login()
        if not ok:
            return "%s: UI up, admin login FAILED (fresh creds?)" % host
        wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
        st = n.get("mesh_status_web_app.cgi")
        return "%s: workMode=%s root_info=%s beacons=%d" % (
            host, wm, st.get("root_info"), len(st.get("beacon_detail") or []))
    except Exception as ex:
        return "%s: unreachable (%s)" % (host, str(ex)[:60])

print("\n--- 193 UI probes ---")
print(probe_ui("192.168.18.1"))      # factory mgmt subnet
print(probe_ui("192.168.8.193"))     # Beryl-reserved IP = means it got a lease / joined

print("\n--- Beryl-side adoption ---")
b = BerylSSH()
rc, out, err = b.run("ip -o -4 neigh | grep -i 'MAC_17'", timeout=15)
print("193 v4 on Beryl:", out.strip() or "(none)")
rc, out, err = b.run("logread | grep 'dnsmasq-dhcp' | grep -i 'ac:8f:a9' | tail -4", timeout=15)
print("193 dhcp:", out.strip() or "(no dhcp)")
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -oE '\"Agents connected\": [0-9]+'", timeout=15)
print("i1905d agents:", out.strip() or "?")
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map -o json 2>/dev/null | tr -d '\n' | head -c 600", timeout=20)
print("conn_map:", out.strip() or "(none)")
b.close()
print("\nDONE")


