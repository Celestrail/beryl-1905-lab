"""Drive 195's GL.iNet RPC over HTTPS :443 from Beryl (L2 that reaches it; PC is NAT-cut).
 [1] https challenge -> login (sha256_crypt local) -> sid
 [2] work_mode + device + wps surface
 [3] FIND the method that puts 195 into EasyMesh-agent + starts onboarding toward the controller
 [4] Beryl readiness re-check (ps + ubus, not pidof)
"""
import os, sys, json, hashlib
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

def curl_rpc(method, params, https=True):
    body = json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params})
    q = body.replace("'", "'\\''")
    sch = "https" if https else "http"
    out = bsh("timeout 10 curl -sk -m 9 %s://%s/rpc -H 'Content-Type: application/json' -d '%s' 2>&1" % (sch, HOST, q))
    # curl may print a warning to stdout with -k? no, warnings go to stderr, captured by 2>&1; strip non-json
    js = out[out.find("{"):] if "{" in out else out
    try:
        return json.loads(js)
    except Exception:
        return {"_raw": out[:300]}

print("== [1] 195 https challenge/login ==")
ch = curl_rpc("challenge", {"username": UNAME})
print("challenge ->", json.dumps(ch)[:240])
res = ch.get("result")
if not res or "nonce" not in res:
    print("https challenge failed - raw:", json.dumps(ch.get("_raw",""))[:300])
    b.close(); raise SystemExit
salt, nonce, alg = res["salt"], res["nonce"], res["alg"]
crypt = G.sha256_crypt(PW, salt)
lhash = hashlib.sha256(("%s:%s:%s" % (UNAME, crypt, nonce)).encode()).hexdigest()
lg = curl_rpc("login", {"username": UNAME, "hash": lhash})
print("login ->", json.dumps(lg)[:200])
sid = lg.get("result", {}).get("sid")

def call(svc, meth, params=None):
    p = [sid, svc, meth] + ([params] if params is not None else [])
    r = curl_rpc("call", p)
    return r.get("result", r.get("error", r.get("_raw")))

if not sid:
    print("login FAILED (wrong pw / not GL.iNet). 195 admin not remotely drivable -> needs physical trigger.")
    b.close(); raise SystemExit

print("== [2] 195 device + work mode ==")
print("device:", json.dumps(call("system","get_device",{"username":UNAME}))[:400])
for svc,meth in (("system","get_work_mode"),("device","get_work_mode"),
                 ("system","get_version"),("system","get_status"),
                 ("wps","get_status"),("system","get_wps_status")):
    try:
        print("  %-26s -> %s" % (".".join([svc,meth]), json.dumps(call(svc,meth))[:220]))
    except Exception as e:
        print("  %-26s EXC %s" % (".".join([svc,meth]), str(e)[:80]))

print("== [3] onboarding / mesh-agent trigger methods ==")
for svc,meth in (("mesh","get_work_mode"),("mesh","set_work_mode"),
                 ("system","set_work_mode"),("device","set_work_mode"),
                 ("mesh","start_onboarding"),("mesh","start_join"),("mesh","join"),
                 ("wps","start_pbc"),("wps","start"),("wps","initiate"),("system","start_wps"),
                 ("mesh","get_wpslist"),("mesh","get_topology")):
    try:
        print("  %-30s -> %s" % (".".join([svc,meth]), json.dumps(call(svc,meth))[:200]))
    except Exception as e:
        print("  %-30s EXC %s" % (".".join([svc,meth]), str(e)[:80]))

print("== [4] Beryl readiness re-check (ps + ubus) ==")
print("mesh procs:", bsh("ps 2>/dev/null | grep -aE 'gl-mesh|i1905d|eco' | grep -av grep | head"))
print("code:", bsh("ubus call gl-mesh get_onbd_code 2>&1"))
print("scan:", bsh("ubus call gl-mesh get_status 2>&1 | grep -aE 'onbd_scan|node_add'"))
b.close()
print("DONE")

