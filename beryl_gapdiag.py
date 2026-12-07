"""Bounded gap-diagnosis: current 193+195 Beryl state, nested-listing, i1905d method names,
and any 'code'/security the beacons advertise vs Beryl. Every grep bounded; no recursion."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH

b = BerylSSH()
def run(label, cmd, timeout=20):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s ====" % label)
    print(out.strip() or "(empty)")
    print()

# 1) current lease + 193/195 radio blocks
run("193 radios now", "ip -o -4 neigh | grep -i ac:8f:a9 | head -1; "
    "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A4 'ac:8f:a9' | head -8")

# 2) Does 195's block now NEST 193 (depth-2 skip warning = 193 under 195)?
run("195 block + skip-repeated warning", "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -iE 'e0:1f:2b|skip repeated|ac:8f:a9' | head -12")

# 3) i1905d actual object path + method names (query the real object, not bare 'i1905d')
run("i1905d object path", "ubus list | grep -iE 'i1905|IEEE1905|WiFiController' | head -20")
run("i1905d methods (first obj)",
    "obj=$(ubus list 2>/dev/null | grep -i 'IEEE1905Security' | head -1 | tr -d ' '); "
    "echo obj=$obj; ubus call \"$obj\" 2>&1 | grep -iE 'method|:|error' | head -30")

# 4) 193's i1905 security object specifically
run("193 (Device.3) i1905 security methods",
    "ubus call 'X_PRPLWARE-COM_WiFiController.Network.Device.3.IEEE1905Security' 2>&1 | grep -iE 'method|=' | head -30")

# 5) any advertised mesh/network code strings on the beacon side we can compare
run("beacon mesh code refs in logs", "logread 2>/dev/null | grep -iE 'ac:8f:a9' | grep -iE 'code|pin|ssids|security|join|reject|denied|auth' | tail -10")

b.close()
print("DONE")
