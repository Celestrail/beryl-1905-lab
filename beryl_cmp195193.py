"""Compare 195 (adopted) vs 193 (in-progress) in Beryl's conn_map; read i1905d log lines for 193."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH

b = BerylSSH()
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null", timeout=25)
lines = out.strip().splitlines()
print("=== conn_map: Device[2] (195, adopted) block ===")
cap = False
for l in lines:
    if "e0:1f:2b" in l:
        cap = True
    if cap:
        print(l)
        if "Device[3]" in l:
            break
print("\n=== conn_map: Device[3] (193) block ===")
cap = False
for l in lines:
    if "ac:8f:a9" in l:
        cap = True
    if cap:
        print(l)

rc, out, err = b.run("logread | grep -iE 'i1905d|mpc|1905' | grep -iE 'ac:8f:a9|e2:1f:2b' | tail -20", timeout=20)
print("\n=== i1905d log about 193 ===")
print(out.strip() or "(no log lines about 193's i1905d)")

rc, out, err = b.run("logread | grep -iE 'i1905d' | tail -15", timeout=20)
print("\n=== recent i1905d log ===")
print(out.strip() or "(none)")
b.close()
print("DONE")
