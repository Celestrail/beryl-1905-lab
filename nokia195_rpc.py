"""Probe 195's GL.iNet web RPC (admin/__PSK_CANDIDATE__): reachability, login, device/mode/WPS state.
Goal: find the RPC that puts 195 into EasyMesh-joiner (mesh agent) mode + starts onboarding,
     so its REAL i1905d agent can complete the PBC with Beryl (option 2).
"""
import os, sys, json, socket, urllib.request, http.cookiejar
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
import gl_router as G

HOST = "192.168.8.195"
UNAME, PW = "admin", "__PSK_CANDIDATE__"

print("== [1] TCP 80 ==")
s = socket.socket(); s.settimeout(5)
try:
    s.connect((HOST, 80)); print("TCP 80 OPEN")
except Exception as e:
    print("TCP 80 FAIL:", e)
finally:
    s.close()

print("== [2] GL.iNet /rpc login ==")
G.BASE = "http://" + HOST
G.cj = http.cookiejar.CookieJar()
G.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(G.cj))
try:
    G.login(UNAME, PW)
except SystemExit as e:
    print("login SystemExit:", e)
except Exception as e:
    print("login EXC:", str(e)[:200])

def r195(m, p=None):
    try:
        r = G.rpc(m, p if p is not None else {})
        return r.get("result", r.get("error", r.get("body", r)))
    except Exception as e:
        return {"_exc": str(e)[:120]}

print("== [3] device + mode + WPS surface ==")
print("device:", json.dumps(r195("system.get_device", {"username": UNAME}))[:500])
for m, p in (
    ("system.get_work_mode", None),
    ("device.get_work_mode", None),
    ("system.get_wps_status", None),
    ("wps.get_status", None),
    ("system.get_status", None),
    ("device.get_status", None),
    ("system.get_version", None),
    ("mesh.get_wpslist", None),
    ("mesh.get_topology", None),
):
    print("  %-26s -> %s" % (m, json.dumps(r195(m, p))[:260]))
print("DONE")

