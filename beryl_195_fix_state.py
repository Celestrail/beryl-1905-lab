"""195 FIX - read-only state capture across ALL layers before acting.
Goal: reconcile why GL web shows Node_b3:81 OFFLINE while open controller
claims Agents=2. No mutations."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
import gl_router as G, hashlib

H195 = "192.168.8.195"
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
CTR_MAC = "MAC_24"   # 195 root/factory MAC
FRONT_MAC = "MAC_26" # 195 fronthaul (the .199 lease)

b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]

print("== [1] 195's own web (is it back up? what mode?) ==")
try:
    c = Beacon2(H195, "admin", PW)
    if c.login():
        j = c.get("login_app.cgi?chk") or {}
        wm = (c.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode") or {}).get("workMode")
        print("195 web UP: onboard=%s gwstatus=%s workMode=%s gwsnum=%s"
              % (j.get("onboard"), j.get("gwstatus"), wm, j.get("gwsnum")))
        ms = c.get("mesh_status_web_app.cgi")
        print("195 root_info:", json.dumps(ms.get("root_info"))[:300])
        print("195 is_rgw:", json.dumps(ms.get("is_rgwSerialNo"))[:160])
        print("195 OnboardStatus beacons:", json.dumps(ms.get("beacon_detail"))[:300])
    else:
        print("195 web: login FAIL (down or re-provisioning)")
except Exception as e:
    print("195 web unreachable:", str(e)[:70])

print("\n== [2] Beryl OPEN controller: who are the 2 agents? ==")
st = bsh("timeout 12 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=18)
try:
    print("Agents connected:", json.loads(st).get("Controller", {}).get("Agents connected"))
except Exception:
    print(st[:200])
# the connected agent detail via AMX per-fronthaul
print("-- AMX fronthaul agents (per-radio) --")
print(bsh("ubus call 'X_PRPLWARE-COM_Agent.Info.Fronthaul' get 2>&1 | head -40"))
print("-- open controller log: the 2 agents' MACs / adopt events --")
print(bsh("grep -aiE 'agent.*connect|onboard|e0:1f:2b|associate' /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null | tail -12"))

print("\n== [3] Beryl GL layer (what the WEB renders) ==")
def rpc(m, p=None):
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (cr, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    return G.rpc("call", [sid, "mesh", m] + ([p] if p is not None else [])).get("result")
try:
    st = rpc("status", {})
    slim = {k: st.get(k) for k in ("onbd_scan_status","node_add_status","onbd_code","connection","topology") if k in st}
    print("GL status:", json.dumps(slim, indent=1)[:600])
except Exception as e:
    print("GL status ERR", str(e)[:100])
try:
    topo = rpc("get_topology", {})
    nodes = topo if isinstance(topo, list) else topo.get("nodes", [])
    print("GL topology nodes:")
    for n in (nodes or []):
        print("   ", json.dumps(n)[:160])
except Exception as e:
    print("topology ERR", str(e)[:100])

print("\n== [4] i1905d + gl-mesh: 195's live frames / add-node verdict ==")
print("-- i1905d last RX from 195 --")
print(bsh("grep -a 'RX src: %s' /var/log/i1905d.log 2>/dev/null | tail -6" % CTR_MAC))
print("-- i1905d RX from 195 front (.85) --")
print(bsh("grep -a 'RX src: %s' /var/log/i1905d.log 2>/dev/null | tail -4" % FRONT_MAC))
print("-- gl-mesh: 195 add/adopt/preconfig lines --")
print(bsh("grep -aiE 'e0:1f:2b|adding agent|add nodes|PRECONFIG-CANDIDATE|direct_candidate' /var/log/gl-mesh 2>/dev/null | tail -14"))
print("-- i1905d neighbours (all ifaces) --")
print(bsh("ubus call i1905d ifaces 2>&1 | grep -aB1 -A4 'neighbours\\|neighbors' | head -40"))

print("\n== [5] 195 physical role (lease + wifi assoc + bss) ==")
print("leases:", bsh("cat /tmp/dhcp.leases 2>/dev/null | grep -ai 'e0:1f:2b' | head"))
print("-- is 195 serving a BSS on Beryl or as its own AP? --")
print(bsh("for i in ra0 rax0 rax3; do iw dev $i station dump 2>/dev/null | grep -aB1 -A3 -i 'e0:1f:2b' | head -8; done"))

b.close()
print("\nDONE")



