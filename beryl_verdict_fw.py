"""(a) verdict from the 21:22-21:24 rooted test (scan finished? adding agent? add_nodes progress?),
(b) locate the official GL-MT3000 firmware / mesh ipk artifacts (GitHub gl-inet/glinet tree + gl-inet.com CDN pattern)."""
import os, sys, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=50):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [a] gl-mesh verdict since the 21:22 rooted test ==")
print(bsh("grep -ahE 'onboarding scan finished|adding agent|add nodes|PRECONFIG|agent scan|direct_candidat|blocked|vie' /var/log/gl-mesh 2>/dev/null | tail -15; "
          "echo '--- i1905d RX of beacons 21:22-21:25 ---'; "
          "grep -ahE '2026/12/05 21:2[2-5]' /var/log/i1905d.log /tmp/log/i1905d.log.0* 2>/dev/null | grep -a 'RX src' | grep -aE 'ac:8f:a9|e0:1f:2b' | tail -4; "
          "echo '--- live status ---'; "
          "true"))
print("== [a2] wpslist/topology now ==")
import gl_router as G, hashlib
G.login("root", os.environ.get("GLPW","__GLPW__"))
ch = G.rpc("challenge", {"username":"root"})["result"]
cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
    ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
def call(m,p=None):
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))
st = call("get_status", {}); st = st.get("status", st) if isinstance(st, dict) else {}
print("onbd_scan:", st.get("onbd_scan_status"), "| node_add:", st.get("node_add_status"), "| onbd_code:", json.dumps(st.get("onbd_code")))
ws = call("get_wps_status", {})
print("wpslist:", json.dumps(ws.get("wpslist", []) if isinstance(ws, dict) else ws)[:400])
b.close()

# (b) find MT3000 firmware artifacts
print("\n== [b] gl-inet/glinet repo tree: MT3000 entries ==")
import urllib.request, urllib.parse
def gh(url, referer=None):
    req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode(errors="replace")
# 1) repo top structure via git trees API (recursive limited)
try:
    tree = json.loads(gh("https://api.github.com/repos/gl-inet/glinet/git/trees/HEAD?recursive=0"))
    for item in tree.get("tree", []):
        print("   ", item["type"], item["path"])
except Exception as e:
    print("   tree err:", str(e)[:120])

