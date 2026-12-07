"""DECISIVE, BOUNDED read: can Beryl emit a Nokia/BSGS root-announce? And does 'kill 195' help or black-hole 193?
Everything short, no recursive greps, no destructive actions.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH

b = BerylSSH()
def run(label, cmd, timeout=25):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s ====" % label)
    print(out.strip()[:1200] or "(empty)")
    print()

# 1) Does the i1905d binary or its ODL have ANY bsgs/nokia/alcl/announce-as-root capability?
run("i1905d vendor strings (bsgs/nokia/alcl)",
    "strings /opt/prplmesh/bin/i1905d 2>/dev/null | grep -iE 'bsgs|nokia|alcl|announce|vendor_root|root_code' | head")

# 2) i1905d ODL method names on the security / onboarding objects (the 'force-join by code/PIN/PBC' surface)
run("i1905d ODL files", "find /opt/prplmesh /usr/share /usr/lib -name '*.odl' 2>/dev/null | head")
run("1905 security/onboard/PBC/PIN methods in ODLs",
    "for f in $(find /opt/prplmesh /usr/share /usr/lib -name '*.odl' 2>/dev/null); do grep -ilE 'PBC|PIN|provision|IEEE1905Security|onboard' \"$f\" 2>/dev/null; done | head; "
    "grep -rhoE 'method [A-Za-z0-9_]+|PBC|PIN|provision' /opt/prplmesh/**/*.odl /usr/share/**/*.odl 2>/dev/null | sort -u | head -40")

# 3) Is 193's L2 path to Beryl literally THROUGH 195? (decides whether 'turn off 195' helps or black-holes 193)
run("193 L2 path (neigh gw + bridge fdb)",
    "ip neigh show | grep -iE 'ac:8f:a9|e0:1f:2b'; echo ---fdb---; "
    "bridge fdb show 2>/dev/null | grep -iE 'ac:8f:a9|e0:1f:2b' | head")

# 4) What does disabling 195's radios cost (13 clients)? current 195 client count
run("195 client count on Beryl",
    "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A20 'e0:1f:2b' | grep -c 'CLIENT['")

b.close()

# 5) 193's own BSGS/provisioning + root-decision fields (from captured config), offline
import json, re
print("==== 193 BSGS/root fields (from out/capabilities.json) ====")
try:
    d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "capabilities.json")))
    s = json.dumps(d)
    for kw in ["BSGS", "ProvisioningCode", "provisioning", "gwwrkmode", "workMode", "onboardStatus", "OnboardStatus", "rootCode", "meshCode", "bsgsCode"]:
        for m in re.finditer(re.escape(kw), s, re.I):
            print("  ", s[max(0, m.start()-40):m.end()+50].replace("\n", " "))
            break
except Exception as ex:
    print("   err", ex)
print("DONE")
