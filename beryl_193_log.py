"""Read Beryl's gl-mesh association log for 193 + final state. Bounded, read-only, safe re 195."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

def run(name, cmd, timeout=30):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:150])
    print()
    return out

# Bounded settle
time.sleep(20)

# gl-mesh logs (authoritative association/onboarding record)
run("gl_mesh_logs",
    "ls -1 /var/log/gl-mesh/ 2>/dev/null; echo ---; "
    "grep -ihE 'ac:8f:a9:fa:82|associat|onboard|onbd|candidate|reject|fail' /var/log/gl-mesh/*.log 2>/dev/null | tail -30")

# current 1905 association state for the 3rd device
run("agents_now", "/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>&1")
run("193_neigh", "ip -o neigh 2>/dev/null | grep -i 'MAC_17'")

# regression (195 + internet must stay green)
run("regress",
    "ping -c1 -W1 192.168.8.195 >/dev/null 2>&1 && echo 195-OK || echo 195-x; "
    "ping -c1 -W2 1.1.1.1 >/dev/null 2>&1 && echo INET-OK || echo INET-X")

b.close()

