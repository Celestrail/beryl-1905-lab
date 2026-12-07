"""Bounded ~3min poll: does Beryl's i1905d adopt handshake for 193 progress past capability to WSC/confirm?
Foreground-only (no background spawner). Re-checks topology type + wpslist at end."""
import os, sys, time, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

MAC193 = "MAC_17"
# track the newest i1905d type per 193-family src so we can see progression
b = BerylSSH()
def tail():
    rc, out, _ = b.run(
        "grep -aE 'src: (ac:8f:a9:fa:82|e6:1f:2b:d1)' /var/log/i1905d.log 2>/dev/null | tail -20; "
        "echo '---GLMESH---'; tail -n 20 /var/log/gl-mesh 2>/dev/null | grep -aE 'scan|adopt|confirm|WSC|onboard|node|1905' | tail -8",
        timeout=30)
    return out

end = time.time() + 180
lastsig = None
seen_types = []
while time.time() < end:
    out = tail()
    # collect distinct i1905d types observed for the 193 family
    for line in out.splitlines():
        if "i1905d.lua" in line and "RX src" in line:
            t = line.split("type: ")[1].split(" mid")[0] if "type: " in line else "?"
            seen_types.append(t)
    sig = (out.count("AP_AUTOCONFIG"), out.count("CONFIRM"), out.count("onboard"), out.count("scan"))
    if sig != lastsig:
        t0 = time.strftime("%H:%M:%S")
        print("[%s] sig WSC=%d CONFIRM=%d onboard=%d scan=%d | types=%s" %
              (t0, *sig, sorted(set(seen_types))[-8:]))
        for line in out.splitlines():
            if any(k in line for k in ("AP_AUTOCONFIG", "CONFIRM", "onboard", "scan", "adopt")):
                print("   ", line.strip()[:150])
    lastsig = sig
    time.sleep(20)

# final authoritative check
b.close()
try:
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
    topo = q("mesh", "get_topology"); cl = topo.get("clients", []) if isinstance(topo, dict) else []
    wl = q("mesh", "get_wps_status"); wps = wl.get("wpslist", []) if isinstance(wl, dict) else []
    e193 = [c for c in cl if (c.get("mac") or "").lower() == MAC193]
    print("\n=== FINAL: 193 in topology:", json.dumps(e193) or "absent",
          "| 193 in wpslist:", json.dumps([w for w in wps if (w.get("mac") or '').lower()==MAC193]) or "NONE")
    print("   topology type: %s (1=mesh-node joined, 2=plain client, 0=sta)" % (e193[0].get("type") if e193 else "?"))
except Exception as e:
    print("final rpc err:", str(e)[:120])
print("DONE")


