"""Read-only: trigger Beryl's onboarding scan, then dump topology + candidates + log."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()
def run(name, cmd, to=40):
    rc, out, err = b.run(cmd, timeout=to)
    print("==== %s (rc=%d) ====" % (name, rc))
    if out.strip():
        print(out[:2500])
    if err.strip():
        print("ERR:", err[:300])
    print()

# Start a controller onboarding scan (does not change config)
run("start_scan", "ubus call gl-mesh start_scan 2>&1 || ubus call gl-mesh scan 2>&1 || echo no-scan-method")
import time
b.run("sleep 8", timeout=30)
run("scan_status", "ubus call gl-mesh status 2>/dev/null | grep -E 'onbd_scan_status|node_add_status|initialized|remain|code'")
run("candidates", "ubus call gl-mesh get_scan_candidates 2>/dev/null; ubus call gl-mesh get_candidates 2>/dev/null; ubus call gl-mesh list_nodes 2>/dev/null; ubus call gl-mesh nodes 2>/dev/null")
run("topology", "ubus call gl-mesh get_topology 2>/dev/null")
run("i1905_neighbors", "ubus call i1905d get_neighbors 2>/dev/null; ubus call i1905d topology 2>/dev/null; ubus call i1905d status 2>/dev/null")
run("log_tail", "grep -aiE '1905|onboard|scan|candidate|agent|easymesh|assoc' /var/log/gl-mesh/gl-mesh.log 2>/dev/null | tail -30; echo ---msg---; grep -aiE 'i1905d|1905|onboard' /var/log/messages 2>/dev/null | tail -20")

b.close()
