"""Drive 195's GL.iNet RPC from BERYL (the L2 that reaches it). PC is NAT-cut; Beryl is not.
 [1] curl challenge to 195:80/rpc from Beryl (is the web up?)
 [2] GL.iNet login (sha256_crypt computed locally) -> sid
 [3] enumerate: get_device, work_mode, wps status, onboarding/mesh trigger methods
 => tells us if I can remotely flip 195 into EasyMesh-agent + start its onboarding (option 2 without a physical power-cycle).
"""
import os, sys, json, hashlib, re
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

HOST = "192.168.8.195"
UNAME = os.environ.get("PW195_USER", "admin")
PW    = os.environ.get("PW195", "__PSK_CANDIDATE__")

b = BerylSSH()
def bsh(cmd, t=40):
    rc, out, err = b.run(cmd, timeout=t)
    return (out or "").strip()

def curl_rpc(method, params):
    body = json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params})
    # single-quote the body; escape any single quotes (none in our JSON)
    q = body.replace("'", "'\\''")
    out = bsh("curl -s -m 8 http://%s/rpc -H 'Content-Type: application/json' -d '%s' 2>/dev/null" % (HOST, q))
    try:
        return json.loads(out)
    except Exception:
        return {"_raw": out[:300]}

print("== [1] 195 web reachable from Beryl? ==")
ch = curl_rpc("challenge", {"username": UNAME})
print("challenge ->", json.dumps(ch)[:300])
res = ch.get("result")
if not res or "nonce" not in res:
    print("no GL.iNet challenge - 195 web not responding as expected (maybe plain Nokia firmware / down / different port)")
    print("raw GET / :"); print(bsh("curl -s -m 6 http://%s/ 2>&1 | head -c 300" % HOST))
    b.close(); print("DONE (web not drivable from Beryl)"); raise SystemExit

print("== [2] login ==")
salt, nonce, alg = res["salt"], res["nonce"], res["alg"]
if alg != 5:
    print("unexpected alg", alg); b.close(); raise SystemExit
crypt = G.sha256_crypt(PW, salt)
lhash = hashlib.sha256(("%s:%s:%s" % (UNAME, crypt, nonce)).encode()).hexdigest()
lg = curl_rpc("login", {"username": UNAME, "hash": lhash})
print("login ->", json.dumps(lg)[:200])
sid = lg.get("result", {}).get("sid")
if not sid:
    print("login failed - wrong pw or 195 uses different auth"); b.close(); raise SystemExit

def call(service, method, params=None):
    p = [sid, service, method] + ([params] if params is not None else [])
    r = curl_rpc("call", p)
    return r.get("result", r.get("error", r.get("_raw")))

print("== [3] device / mode / onboarding surface ==")
print("device:", json.dumps(call("system", "get_device", {"username": UNAME}))[:400])
for svc, meth in (("system","get_work_mode"),("device","get_work_mode"),
                  ("system","get_version"),("system","get_status"),
                  ("wps","get_status"),("system","get_wps_status"),
                  ("mesh","get_wpslist"),("mesh","get_topology"),
                  ("device","get_wifi"),("system","get_wifi")):
    try:
        print("  %-28s -> %s" % (".".join([svc,meth]), json.dumps(call(svc,meth))[:200]))
    except Exception as e:
        print("  %-28s EXC %s" % (".".join([svc,meth]), str(e)[:80]))
b.close()
print("DONE")

