"""Open WPS window on Beryl's REAL WPS ubus objects (WiFi.*.WPS). Then verify. 193 yellow, 195 safe."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

def run(name, cmd, timeout=30):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:180])
    print()
    return out

# WPS objects that exist (from the list)
objs = ["WiFi.AccessPoint.1.WPS", "WiFi.AccessPoint.2.WPS",
        "WiFi.AccessPoint.WPS", "WiFi.EndPoint.WPS"]

for obj in objs:
    # discover its methods (call with no method -> usage lists methods)
    run("%s methods" % obj, "ubus call '%s' 2>&1 | grep -iE 'method|Initiate|Cancel|Status|Pairing' | head -12" % obj)

# Now call InitiateWPSPBC on each (isRelay true = the controller-initiated multi-ap path)
for obj in objs:
    run("InitiateWPSPBC(relay=true) %s" % obj,
        "ubus call '%s' InitiateWPSPBC '{\"isRelay\": true}' 2>&1 | head -6" % obj)

# verify: gl-mesh node_add / wps + prplware association status
run("verify", "ubus call gl-mesh status 2>/dev/null | tr -d '\\\\' | grep -iE 'node_add|\"wps\"|onbd_scan'")
run("agents", "/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -oE 'Agents connected.: [0-9]+'")

b.close()
