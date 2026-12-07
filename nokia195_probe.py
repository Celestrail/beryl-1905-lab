"""Probe Nokia WiFi Beacon 2 @195: reachability + GL.iNet-style RPC surface.
 [1] TCP 80 reachability
 [2] GL.iNet challenge/login flow with admin/__PSK_CANDIDATE__ (reuse gl_router crypt)
 [3] device identity + work-mode + any WPS/mesh/onboarding method
 Then Beryl pre-arm: new_join_confirmed=1, onboard=1, gl-mesh restart, i1905d ready, trigger scan.
"""
import os, sys, json, hashlib, time
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G
import socket, urllib.request, http.cookiejar

TARGET = "192.168.8.195"
UNAME, PW = "admin", "__PSK_CANDIDATE__"

print("== [1] reachability ==")
s = socket.socket(); s.settimeout(4)
try:
    s.connect((TARGET, 80)); print("TCP 80 OPEN")
except Exception as e:
    print("TCP 80 FAIL:", e)
finally:
    s.close()

print("== [2] GL.iNet RPC login on 195 ==")
G.BASE = "http://" + TARGET
cj195 = http.cookiejar.CookieJar()
G.cj = cj195
G.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj195))
try:
    G.login(UNAME, PW)
except SystemExit as e:
    print("login exited:", e)
except Exception as e:
    print("login EXC:", str(e)[:200])

def r195(m, p=None):
    r = G.rpc(m, p if p is not None else {})
    return r.get("result", r.get("error", r.get("body", r)))

print("== [3] identity + work-mode + onboarding methods ==")
try:
    print("device:", json.dumps(r195("system.get_device", {"username": UNAME}))[:400])
except Exception as e:
    print("device EXC:", str(e)[:120])
for m in ("system.get_work_mode", "device.get_work_mode", "system.get_wps_status",
          "wps.get_status", "system.get_status", "system.get_version"):
    try:
        print("  %-24s -> %s" % (m, json.dumps(r195(m))[:200]))
    except Exception as e:
        print("  %-24s EXC %s" % (m, str(e)[:80]))

# Beryl re-arm (independent of 195 outcome)
print("== [4] Beryl pre-arm for a live join ==")
b = BerylSSH()
def bsh(cmd, t=90):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"
print(bsh("uci set gl-mesh.@base[0].new_join_confirmed=1; uci set gl-mesh.@base[0].onboard=1; uci commit gl-mesh; "
          "/etc/init.d/gl-mesh restart 2>/dev/null; sleep 10; "
          "echo pid=$(pidof gl-mesh) i1905d_pid=$(pidof i1905d); "
          "grep -a 'i1905d is ready\\|i1905d ready' /var/log/gl-mesh | tail -1; "
          "grep -ac 'cntr has no pubkey' /var/log/gl-mesh", t=90))
# Beryl RPC helper
G2 = G
G2.BASE = "http://192.168.8.1"
G2.cj = http.cookiejar.CookieJar()
G2.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(G2.cj))
G2.login("root", os.environ.get("GLPW", "__GLPW__"))
ch = G2.rpc("challenge", {"username": "root"})["result"]
cr = G2.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
sid = G2.rpc("login", {"username": "root", "hash": hashlib.sha256(
    ("root:%s:%s" % (cr, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
def brpc(m, p=None):
    r = G2.rpc("call", [sid, "mesh", m] + ([p] if p is not None else []))
    return r.get("result", r.get("error"))
print("code:", json.dumps(brpc("get_onbd_code", {})))
print("trigger ->", json.dumps(brpc("trigger_onbd_scan", {}))[:80])
print("wpslist:", json.dumps(brpc("get_wps_status", {}).get("wpslist", [])))
print("mesh_node:", bsh("cat /proc/gl-black_white_list/mesh_node").strip())
b.close()
print("DONE")


