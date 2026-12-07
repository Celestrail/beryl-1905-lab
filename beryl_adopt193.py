"""One-shot verdict: did Beryl adopt 193 now that 195 is removed?
RX from 193, Beryl->193 TX (claim), gl-mesh adopt/confirm lines, mesh table."""
import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

MAC193 = "MAC_17"
MAC195 = "MAC_24"

b = BerylSSH()
cmds = [
  ("193 RX into Beryl (i1905d)",
   "grep -a 'RX src: %s' /var/log/i1905d.log 2>/dev/null | tail -12" % MAC193),
  ("Beryl -> 193 directed TX (claim attempt)",
   "grep -a 'dst: %s' /var/log/i1905d.log 2>/dev/null | tail -12" % MAC193),
  ("193 onb/WSC/RENEW lines",
   "grep -a '%s' /var/log/i1905d.log 2>/dev/null | grep -aiE 'AP_AUTOCONFIG|WPS|RENEW|SEARCH|ONBOARD' | tail -12" % MAC193),
  ("gl-mesh adopt/confirm/node_add lines",
   "grep -aiE 'adopt|confirm|node_add|onboard|%s' /var/log/gl-mesh* 2>/dev/null | tail -15" % MAC193),
]
for title, cmd in cmds:
    rc, out, _ = b.run(cmd, timeout=30)
    print("\n=== %s ===" % title)
    print(out.strip() or "(none)")
b.close()

print("\n\n############ BERYL MESH TABLE (live) ############")
try:
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
    st = q("mesh", "get_status"); s = st.get("status") if isinstance(st, dict) else st
    print("onbd_scan_status :", s.get("onbd_scan_status"))
    print("node_add_status  :", s.get("node_add_status"))
    wps = q("mesh", "get_wps_status"); wl = wps.get("wpslist", []) if isinstance(wps, dict) else []
    print("\nwpslist (full):")
    for e in wl:
        print("  ", json.dumps(e))
    nokia = [e for e in wl if (e.get("mac") or "").lower() in (MAC193, MAC195)]
    print("\nNOKIA in wpslist:", [e.get("mac") for e in nokia] or "NONE")
    topo = q("mesh", "get_topology"); cl = topo.get("clients", []) if isinstance(topo, dict) else []
    on = [c.get("mac") for c in cl if (c.get("mac") or "").lower() in (MAC193, MAC195)]
    print("NOKIA in topology clients:", on or "NONE")
    print("total topology clients:", len(cl))
except Exception as e:
    print("mesh RPC err:", str(e)[:200])


