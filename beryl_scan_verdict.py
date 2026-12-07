import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=50):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] did the 20:29:51 scan finish yet? ==")
print(bsh("grep -aE 'onboarding scan finished|adding agent|add nodes' /var/log/gl-mesh /tmp/log/gl-mesh* 2>/dev/null | grep -a '20:2' | tail -5; echo '--- newest gl-mesh log lines ---'; tail -6 /var/log/gl-mesh 2>/dev/null"))

print("== [2] direct_candidate_allowed: where set, what value ==")
print(bsh("grep -an 'direct_candidate_allowed' /usr/local/lib/lua/5.4/gl/mesh/*.lua 2>/dev/null | head -12; "
          "echo '--- context around definition ---'; "
          "grep -an -B2 -A6 'direct_candidate_allowed *= *' /usr/local/lib/lua/5.4/gl/mesh/*.lua 2>/dev/null | head -40"))

print("== [3] is it a uci/features flag? ==")
print(bsh("uci show gl-mesh | grep -iE 'direct|candidat|preconfig'; echo '---'; "
          "strings /usr/local/lib/lua/5.4/gl/mesh/features.lua 2>/dev/null | grep -iE 'direct|candidat|scan' | head"))

print("== [4] gl-mesh log level now (to raise DEBUG for rejection reason) ==")
print(bsh("uci get gl-mesh.@base[0].log_level; grep -ac 'debug' /var/log/gl-mesh 2>/dev/null"))

# [5] if the scan already finished 'failed', raise log to DEBUG + re-fire
st = {}
try:
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def call(m,p=None):
        r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
        return r.get("result", r.get("error"))
    s = call("get_status", {})
    st = s.get("status", s) if isinstance(s, dict) else {}
    print("== [5] live status: onbd_scan=%s node_add=%s ==" % (st.get("onbd_scan_status"), st.get("node_add_status")))
except Exception as e:
    print("RPC err", str(e)[:100])

b.close()
print("DONE")

