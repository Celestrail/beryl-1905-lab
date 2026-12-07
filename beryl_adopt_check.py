import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=50):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] services alive? ==")
print(bsh("ps -w | grep -E 'i1905d|gl-mesh' | grep -v grep"))
print("== [2] new_join_confirmed still 1? ==")
print(bsh("uci get gl-mesh.@base[0].new_join_confirmed; uci get gl-mesh.@base[0].onboard"))

print("== [3] rotated i1905d logs: new SEARCH RX during scan window (20:29-20:33) ==")
print(bsh("grep -ahE '2026/12/05 20:3[0-3]' /var/log/i1905d.log /tmp/log/i1905d.log.0* 2>/dev/null | grep -a 'RX' | grep -aiE 'ac:8f:a9|e0:1f:2b' | tail -8"))

print("== [4] gl-mesh: agent-scan VIE verdict + scan finish line ==")
print(bsh("grep -aE 'agent scan|adding agent|add nodes|onboarding scan finished|invalid format|parse_agent|vie' /var/log/gl-mesh /var/log/gl-mesh-wld /tmp/log/gl-mesh* 2>/dev/null | tail -20"))

print("== [5] current wpslist + node_add + onbd status ==")
try:
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def call(m,p=None):
        r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
        return r.get("result", r.get("error"))
    st = call("get_status", {})
    st = st.get("status", st) if isinstance(st, dict) else {}
    print("onbd_scan:", st.get("onbd_scan_status"), "| node_add:", st.get("node_add_status"), "| onbd_code:", json.dumps(st.get("onbd_code")))
    ws = call("get_wps_status", {})
    print("wpslist:", json.dumps(ws.get("wpslist", []) if isinstance(ws, dict) else ws)[:500])
    topo = call("get_topology", {})
    if isinstance(topo, dict):
        for k in ("nodes","agents","clients","devices"):
            if k in topo:
                print("%s:" % k, json.dumps(topo[k])[:400])
except Exception as e:
    print("RPC err", str(e)[:150])

print("== [6] known_al_macs nft set still holds both beacons? ==")
print(bsh("nft list table bridge ieee1905 2>/dev/null | grep -aA4 'set known_al_macs' | head -6"))
b.close()
print("DONE")

