"""Fresh state: 193 lease, Beryl autoconfig activity to 193, 193 UI reachability on all known IPs.
Decides whether to (a) drive via 195's UI, (b) physical power-cycle 193, or (c) it's already done."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH

b = BerylSSH()
def run(label, cmd, timeout=20):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s ====" % label)
    print(out.strip()[:900] or "(empty)")
    print()

run("193 lease on Beryl", "ip -o -4 neigh | grep -i ac:8f:a9 | head -2")
run("autoconfig pushes to 193 (last 300s)",
    "awk '/AP_AUTOCONFIGURATION_RESPONSE/ && /ac:8f:a9/' /var/log/i1905d.log | tail -3; echo ---; "
    "grep -c 'AP_AUTOCONFIGURATION_RESPONSE.*ac:8f:a9' /var/log/i1905d.log 2>/dev/null")
run("any 193 reject/deny/ap_disabled",
    "grep -iE 'ac:8f:a9' /var/log/i1905d.log | grep -iE 'reject|denied|fail|error|disable' | tail -5")
run("193 conn_map radios", "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A5 'ac:8f:a9' | head -8")
b.close()

# 193 UI reachability (fresh)
from nokia_beacon2 import Beacon2
PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
print("=== 193 UI probes (fresh) ===")
for host in ["192.168.8.193", "192.168.18.1", "192.168.8.195"]:
    try:
        n = Beacon2(host, "admin", PASS)
        ok = n.login()
        print("  %s : %s" % (host, "login OK" if ok else "up-but-login-FAIL"))
        if ok:
            try:
                print("     workMode:", n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
            except Exception:
                pass
    except Exception as ex:
        print("  %s : unreachable (%s)" % (host, str(ex)[:40]))
print("DONE")

