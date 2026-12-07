"""Read-only: verify Beryl's onboarding listener is live and capture controller state."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()
Q = [
    ("mesh_status", "ubus call gl-mesh status 2>/dev/null; echo; ubus call gl-mesh get_onboarding_status 2>/dev/null; echo; ubus call gl-mesh scan 2>/dev/null"),
    ("mesh_log", "tail -n 40 /var/log/gl-mesh/gl-mesh.log 2>/dev/null; echo ---syslog---; grep -iE 'mesh|1905|onboard|i1905d|wld' /var/log/messages 2>/dev/null | tail -25"),
    ("1905_multicast", "brctl show 2>/dev/null; echo ---; ubus call i1905d 2>/dev/null; ls -la /var/run/ubus 2>/dev/null | head"),
    ("i1905d_iface", "cat /sys/class/net/wlan0/operstate 2>/dev/null; ip -br addr 2>/dev/null | grep -E 'wlan|br-|1905' | head"),
    ("gl_mesh_methods", "ubus call gl-mesh 2>&1 | grep -oE '\"[a-z_]+' | tr -d '\"' | sort -u | head -60"),
]
for name, cmd in Q:
    rc, out, err = b.run(cmd, timeout=40)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out[:3000] if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:200])
    print()

b.close()
