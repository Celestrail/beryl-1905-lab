"""Settle + confirm the 195 adoption is STABLE and FUNCTIONAL:
[1] 45s settle, then open controller Agents connected (stable at 2?)
[2] 195's own mesh view once web returns: root_info / is it a beacon of Beryl?
[3] GL layer: did gl-mesh complete 'add nodes' for e0:1f:2b? (EasyMesh provisioning)
[4] 195 backhaul / SSIDs (does it now carry Beryl's network?)
Read-only, bounded."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

H195 = "192.168.8.195"
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
CTR_MAC = "MAC_24"
BERYL_MAC = "MAC_09"

b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]

print("== [1] settle 45s, then open-controller stability ==")
time.sleep(45)
for i in range(4):
    st = bsh("timeout 12 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=18)
    try:
        ag = json.loads(st).get("Controller", {}).get("Agents connected")
    except Exception:
        ag = "?"
    print("  read%d: Agents connected=%s" % (i+1, ag))
    time.sleep(12)

print("\n== [2] 195's own mesh view (once web is back) ==")
got = False
for attempt in range(8):
    try:
        c = Beacon2(H195, "admin", PW)
        if c.login():
            j = c.get("login_app.cgi?chk") or {}
            print("195 chk: onboard=%s gwstatus=%s" % (j.get("onboard"), j.get("gwstatus")))
            try:
                ms = c.get("mesh_status_web_app.cgi")
                print("195 root_info:", json.dumps(ms.get("root_info"))[:300])
                print("195 is_rgwSerialNo:", json.dumps(ms.get("is_rgwSerialNo"))[:160])
                print("195 OnboardStatus beacons:")
                for bcn in (ms.get("beacon_detail") or []):
                    print("   ", json.dumps(bcn)[:180])
                got = True
            except Exception as e:
                print("195 mesh_status ERR", str(e)[:80])
            c.close() if hasattr(c, "close") else None
            break
        else:
            print("  195 not reachable yet (reboot/provision); retry")
    except Exception as e:
        print("  195 unreachable (%s); retry" % str(e)[:50])
    time.sleep(12)
if not got:
    print("195 web never came back in this window - will report Beryl-side state instead")

print("\n== [3] GL layer: did gl-mesh complete add-nodes for 195? ==")
print("-- gl-mesh add-node / onboarding verdict lines --")
print(bsh("grep -aiE 'adding agent|add nodes (success|fail)|PRECONFIG-CANDIDATE|e0:1f:2b' /var/log/gl-mesh 2>/dev/null | tail -12"))
print("-- gl-mesh topology (does 195 show as a node?) --")
print(bsh("grep -aiE 'e0:1f:2b' /var/log/gl-mesh 2>/dev/null | tail -5"))
# i1905d neighbours: is 195 a learned i1905 neighbour now?
print("-- i1905d eth1 neighbours --")
print(bsh("ubus call i1905d ifaces 2>&1 | grep -aA5 'eth1' | head -10"))

print("\n== [4] 195 backhaul / SSIDs (carrying Beryl's network?) ==")
print("-- 195 leases (fronthaul STA + mcast) --")
print(bsh("cat /tmp/dhcp.leases 2>/dev/null | grep -ai 'e0:1f:2b' | head"))
print("-- 195 associated as STA on Beryl's radios --")
print(bsh("for i in ra0 rax0 rax3; do echo \"### $i\"; iw dev $i station dump 2>/dev/null | grep -aB1 -A4 -iE 'e0:1f:2b' | head -14; done"))

b.close()
print("\nDONE")


