"""Post-wipe monitor: 193 OOB state + Beryl adoption. ~4 min total."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
print("Waiting 180s for 193 wipe+reboot...")
time.sleep(180)

print("\n--- 193 UI probes ---")
for host in ["192.168.18.1", "192.168.8.193"]:
    try:
        n = Beacon2(host, "admin", PASS)
        if n.login():
            wm = None; st = None
            try:
                wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
            except Exception as ex:
                print("  workMode ERR:", str(ex)[:70])
            try:
                st = n.get("mesh_status_web_app.cgi")
            except Exception as ex:
                print("  mesh_status ERR:", str(ex)[:70])
            print("  %s: UP, admin OK, workMode=%s, root_info=%s, beacons=%s" % (
                host, wm, st.get("root_info") if st else "?",
                (st.get("beacon_detail") if st else "ERR")))
        else:
            print("  %s: UI up, admin login FAILED (OOB creds?)" % host)
    except Exception as ex:
        print("  %s: unreachable (%s)" % (host, str(ex)[:60]))

print("\n--- Beryl-side adoption ---")
b = BerylSSH()
rc, out, err = b.run("ip -o -4 neigh | grep -i 'MAC_17'", timeout=15)
print("193 v4 on Beryl:", out.strip() or "(none)")
rc, out, err = b.run("logread | grep 'dnsmasq-dhcp' | grep -i 'ac:8f:a9' | tail -5", timeout=15)
print("193 dhcp:", out.strip() or "(none)")
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -oE '\"Agents connected\": [0-9]+'", timeout=15)
print("i1905d agents:", out.strip() or "?")
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -E 'Device\\[|ac:8f:a9' | head -20", timeout=20)
print("conn_map 193 lines:", out.strip() or "(none)")
b.close()
print("\nDONE")


