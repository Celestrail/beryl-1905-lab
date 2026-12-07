"""Log into 195's root-level CGI (https://192.168.8.195/...) from Beryl and test the WPS-PBC command.
 [1] GET login_web_app.cgi + main_web_app.cgi raw responses (auth scheme)
 [2] POST login variants (JSON / form) -> find the session token
 [3] with session: command_web_app.cgi {"cmd":"get_wps_connect_pbc"} (remote button-press = 195 starts mesh onboarding)
 [4] BEFORE that: Beryl side - trigger_onbd_scan to open the 120s window + serve code
"""
import os, sys, json, hashlib, time
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return (out or "").strip()

H = "192.168.8.195"
CK = "/tmp/_ck195"

def g195(url):
    return bsh("rm -f %s; timeout 10 curl -sk -c %s -b %s '%s' 2>&1 | head -c 500" % (CK, CK, CK, url.replace("'", "'\\''")), t=25)

def p195(url, body, ctype="application/json"):
    bq = body.replace("'", "'\\''")
    return bsh("timeout 10 curl -sk -c %s -b %s '%s' -H 'Content-Type: %s' --data '%s' 2>&1 | head -c 600" % (CK, CK, url.replace("'", "'\\''"), ctype, bq), t=25)

print("== [1] CGI raw responses ==")
print("login GET :", g195("https://%s/login_web_app.cgi" % H)[:300].replace("\n"," ")[:300])
print("main GET  :", g195("https://%s/main_web_app.cgi" % H)[:300].replace("\n"," ")[:300])

print("== [2] login POST variants ==")
v1 = p195("https://%s/login_web_app.cgi" % H, json.dumps({"username":"admin","password":"__PSK_CANDIDATE__"}))
print("  json  :", v1[:300])
v2 = p195("https://%s/login_web_app.cgi" % H, "username=admin&password=__PSK_CANDIDATE__", "application/x-www-form-urlencoded")
print("  form  :", v2[:300])
v3 = p195("https://%s/login_web_app.cgi" % H, json.dumps({"user":"admin","pwd":"__PSK_CANDIDATE__"}))
print("  user/pwd:", v3[:300])
print("cookies   :", bsh("cat %s 2>/dev/null | tail -5" % CK, t=15))

print("== [3] command CGI probe (pre-login, may 401) ==")
c0 = p195("https://%s/command_web_app.cgi" % H, json.dumps({"cmd":"get_wps_connect_pbc"}))
print("  cmd pre-login:", c0[:200])

print("== [4] BERYL: open onboarding window + code, then fire 195 PBC ==")
# login for Beryl RPC
import gl_router as G
G.login("root", os.environ.get("GLPW","__GLPW__"))
ch = G.rpc("challenge", {"username":"root"})["result"]
cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
    ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
def brpc(m,p=None):
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))
print("trigger_onbd_scan ->", json.dumps(brpc("trigger_onbd_scan", {}))[:80])
time.sleep(5)
code = json.dumps(brpc("get_onbd_code", {}))
print("onbd_code:", code[:160])
before_m = int(bsh("wc -l < /var/log/gl-mesh").strip() or 0)
before_i = int(bsh("wc -l < /var/log/i1905d.log").strip() or 0)
print("fire 195 WPS-PBC command (post-login cookie jar):")
c1 = p195("https://%s/command_web_app.cgi" % H, json.dumps({"cmd":"get_wps_connect_pbc"}))
print("  ->", c1[:300])
time.sleep(20)
print("== PBC aftermath (20s) ==")
print("i1905d RX new:", bsh("awk -v m=%d 'NR>m' /var/log/i1905d.log | grep -a 'RX src: e0:1f\\|RX src: ac:8f' | tail -8" % before_i, t=30))
print("gl-mesh new  :", bsh("awk -v m=%d 'NR>m' /var/log/gl-mesh | grep -aiE 'PRECONFIG|candidat|authorized|adding agent|add nodes|scan|error|nil' | tail -12" % before_m, t=30))
print("wpslist      :", json.dumps([(e.get("mac"),e.get("status")) for e in (brpc("get_wps_status",{}).get("wpslist") or []) if isinstance(e,dict)])[:400])
b.close()
print("DONE")


