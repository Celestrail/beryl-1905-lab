"""FINAL confirmation: is 195 now a genuine beacon/agent under Beryl, on which
stack (open prplmesh vs GL), and is it functional? Read-only."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

H195 = "192.168.8.195"
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
CTR_MAC = "MAC_24"
BERYL_MAC = "MAC_09"

print("== [1] 195's own mesh view (is it now a beacon of Beryl?) ==")
try:
    c = Beacon2(H195, "admin", PW)
    if c.login():
        j = c.get("login_app.cgi?chk") or {}
        print("195 chk: onboard=%s workMode=%s gwstatus=%s" %
              (j.get("onboard"), j.get("workMode"), j.get("gwstatus")))
        try:
            ms = c.get("mesh_status_web_app.cgi")
            print("195 root_info:", json.dumps(ms.get("root_info"))[:300])
            print("195 is_rgwSerialNo:", json.dumps(ms.get("is_rgwSerialNo"))[:200])
            print("195 beacon_detail:", json.dumps(ms.get("beacon_detail"))[:400])
            print("195 OnboardStatus entries:")
            for b in (ms.get("beacon_detail") or []):
                print("   ", json.dumps(b)[:160])
        except Exception as e:
            print("195 mesh_status ERR", str(e)[:80])
        c.close() if hasattr(c, "close") else None
    else:
        print("195 web login FAIL (may be re-provisioning)")
except Exception as e:
    print("195 unreachable:", str(e)[:80])

b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]

print("\n== [2] Beryl open prplmesh: is 195 a registered agent? ==")
st = bsh("timeout 12 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=18)
print(st[:500])
# agents list via beerocks_cli
for q in ("controller", "agent", "agentlist", "show agents"):
    r = bsh("timeout 10 /opt/prplmesh/bin/beerocks_cli '%s' 2>&1 | head -25" % q, t=18)
    if "e0:1f:2b" in r or "Agent" in r and "Agents" in r:
        print("### beerocks_cli '%s':" % q)
        print(r[:800])
# AMX agent info objects
print("-- AMX Agent objects (195 = a second fronthaul agent?) --")
print(bsh("ubus list 2>/dev/null | grep -aE 'Fronthaul|AgentConnected' | head -12"))
print("-- AgentConnectedEvent.AgentConnected neighbours --")
print(bsh("ubus call 'X_PRPLWARE-COM_Controller.AgentConnectedEvent.AgentConnected' get 2>&1 | head -30"))

print("\n== [3] i1905d + gl-mesh adopt lines for 195 ==")
print("-- i1905d RX(195) last 8 --")
print(bsh("grep -a 'RX src: %s' /var/log/i1905d.log 2>/dev/null | tail -8" % CTR_MAC))
print("-- i1905d neighbours on eth1/ra0/rax0 --")
print(bsh("ubus call i1905d ifaces 2>&1 | grep -aA4 -E 'eth1|ra0|rax0' | head -30"))
print("-- gl-mesh: 195 lines --")
print(bsh("grep -aiE 'e0:1f:2b|adding agent|add nodes|PRECONFIG-CANDIDATE' /var/log/gl-mesh 2>/dev/null | tail -10"))

print("\n== [4] did 195 get a backhaul/wire role under Beryl? (wired + wifi) ==")
print("-- 195 lease on Beryl --")
print(bsh("cat /tmp/dhcp.leases 2>/dev/null | grep -ai 'e0:1f:2b' | head"))
print("-- 195 as a WiFi-associated station on Beryl --")
print(bsh("for i in ra0 rax0 rax3; do echo \"### $i\"; iw dev $i station dump 2>/dev/null | grep -aB1 -A3 -i 'e0:1f:2b' | head -12; done"))

b.close()
print("\nDONE")


