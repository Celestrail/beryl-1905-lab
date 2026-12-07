"""DECISIVE rooted adopt test on Beryl (GL.iNet):
 [1] trigger_onbd_scan param variants (direct-candidate admission flags).
 [2] during the scan: fire type-4 VENDOR frames (agent-scan VIE) from both beacon MACs,
     capturing gl-mesh DEBUG verdict lines (tail /var/log/gl-mesh before/after).
 [3] explicit add_nodes {maclist=[193,195]} in a long-running thread (controller ECDH path)
     while frames keep flowing; capture the 'add nodes success' / wpslist / topology flip.
All captures land in beryl_rooted_adopt.log."""
import os, sys, json, hashlib, time, threading, re
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

LOG = open(os.path.join(os.getcwd(), "beryl_rooted_adopt.log"), "a", buffering=1)
def slog(tag, msg):
    line = "%s %s | %s" % (time.strftime("%H:%M:%S"), tag, msg)
    print(line, flush=True); LOG.write(line + "\n")

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out

def rpc_call(m, p=None, timeout=25):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    import urllib.request, http.cookiejar
    # use gl_router.rpc with longer timeout for add_nodes
    import gl_router
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))

slog("MAIN","=== ROOTED ADOPT TEST START ===")

print("== [1] trigger_onbd_scan param variants ==")
for variant in ({}, {"direct_candidate_allowed":1}, {"direct":1}, {"allow_direct":1}, {"candidate":1}, {"preconfig":1}):
    try:
        r = rpc_call("trigger_onbd_scan", variant)
        print("trigger %s -> %s" % (json.dumps(variant), json.dumps(r)[:120]))
    except Exception as e:
        print("trigger %s ERR %s" % (json.dumps(variant), str(e)[:80]))

# grab frames (type-4 vendor frames with agent-scan VIE, Beryl-built earlier)
f193 = bsh("cat /tmp/_fz_193_vs.hex 2>/dev/null").strip() or bsh("cat /tmp/_fr_193.hex 2>/dev/null").strip()
f195 = bsh("cat /tmp/_fz_195_vs.hex 2>/dev/null").strip() or bsh("cat /tmp/_fr_195.hex 2>/dev/null").strip()
slog("MAIN","frame bytes 193=%d 195=%d" % (len(f193)//2, len(f195)//2))

from scapy.all import conf, Ether, Raw, sendp
IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
F193 = Ether(dst="MAC_03", src="MAC_17", type=0x893a) / Raw(load=bytes.fromhex(f193))
F195 = Ether(dst="MAC_03", src="MAC_24", type=0x893a) / Raw(load=bytes.fromhex(f195))

stop = {"run": True}
sent = {}
def pump(secs):
    end = time.time()+secs
    while stop["run"] and time.time() < end:
        for nm, fr in (("193",F193),("195",F195)):
            try: sendp(fr, iface=IF, loop=0, verbose=False); sent[nm]=sent.get(nm,0)+1
            except Exception: pass
        time.sleep(2)

# gl-mesh log offset before
off0 = bsh("stat -c %s /var/log/gl-mesh 2>/dev/null").strip() or "0"
slog("MAIN","gl-mesh log offset before: %s" % off0)

print("== [2] trigger scan + fire 30s + capture gl-mesh DEBUG verdict ==")
try: rpc_call("trigger_onbd_scan", {})
except Exception as e: slog("TRIG","err %s"%str(e)[:60])
p = threading.Thread(target=pump, args=(30,), daemon=True); p.start()
time.sleep(30)
stop["run"]=False; p.join(timeout=5)
slog("MAIN","sent in [2]: %s" % json.dumps(sent))

# wait for the scan to finish (2min window), tail gl-mesh log for verdict lines
time.sleep(10)
off1 = bsh("stat -c %s /var/log/gl-mesh 2>/dev/null").strip() or "0"
out = bsh("tail -c +%s /var/log/gl-mesh 2>/dev/null | grep -aiE 'agent scan|vie|candidat|PRECONFIG|adding|add nodes|direct|blocked|failed|finished' | tail -30; echo '--- scan verdict ---'; tail -20 /var/log/gl-mesh 2>/dev/null | grep -a 'onboarding scan' | tail -4", t=50)
print("== gl-mesh verdict lines ==")
print(out if out.strip() else "(empty)")
slog("GLMESH", out[:1500] if out.strip() else "(empty)")

print("== [3] explicit add_nodes {maclist} (controller ECDH path, long wait) ==")
import gl_router
def add_nodes_call():
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    # bump RPC HTTP timeout for the blocking call
    G.opener = G.urllib.request.build_opener(G.urllib.request.HTTPCookieProcessor(G.cj))
    import socket
    old = socket.getdefaulttimeout
    try:
        r = G.rpc("call",[sid,"mesh","add_nodes",{"maclist":["MAC_17","MAC_24"]}])
        return r
    except Exception as e:
        return {"_exc": str(e)[:150]}

p2 = threading.Thread(target=pump, args=(90,), daemon=True); p2.start()
res = add_nodes_call()
slog("ADDNODES", json.dumps(res)[:500])
print("add_nodes ->", json.dumps(res)[:400])

stop["run"]=False; p2.join(timeout=5)

print("== [4] final state: wpslist + topology + nodes ==")
try:
    st = rpc_call("get_status", {})
    st = st.get("status", st) if isinstance(st, dict) else {}
    ws = rpc_call("get_wps_status", {})
    wl = ws.get("wpslist", []) if isinstance(ws, dict) else []
    topo = rpc_call("get_topology", {})
    nodes = []
    if isinstance(topo, dict):
        for k in ("nodes","agents","devices","son_nodes"):
            if k in topo: nodes = topo[k]; break
    print("onbd_scan:", st.get("onbd_scan_status"), "| node_add:", st.get("node_add_status"))
    print("wpslist:", json.dumps(wl)[:600])
    print("topology nodes:", json.dumps(nodes)[:700])
    # check if the beacons made it into the node db
    out = bsh("grep -ahE 'adding agent|add nodes|node_add' /var/log/gl-mesh 2>/dev/null | tail -8")
    print("== gl-mesh add-nodes lines ==")
    print(out if out.strip() else "(none)")
except Exception as e:
    print("final-state err", str(e)[:150])
b.close()
slog("MAIN","=== ROOTED ADOPT TEST END ===")
print("DONE")


