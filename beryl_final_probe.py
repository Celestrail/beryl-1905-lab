"""Final-step probe:
 [1] FRESH onboarding code (the 9232 is long expired) + confirm remain/code
 [2] confirm both beacons still registered (wpslist + /proc mesh_node)
 [3] run ONE scan with full window; poll onbd_scan_status / node transition ~150s
 [4] after scan, retry add_nodes (info may now be populated if a real beacon responded)
 [5] any onbd-code value printed in gl-mesh log"""
import os, sys, json, hashlib, time
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=90):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

def rpc_call(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))

print("== [1] FRESH onboarding code ==")
print(json.dumps(rpc_call("get_onbd_code", {})))

print("== [2] registered state ==")
ws = rpc_call("get_wps_status", {})
print("wpslist:", json.dumps([(e.get("mac"),e.get("model"),e.get("status")) for e in ws.get("wpslist",[])] if isinstance(ws,dict) else ws))
print("mesh_node proc:", bsh("cat /proc/gl-black_white_list/mesh_node 2>/dev/null").strip() or "(empty)")

print("== [3] one scan, full window, poll node transition ==")
before = int(bsh("wc -l < /var/log/gl-mesh").strip() or 0)
rpc_call("trigger_onbd_scan", {})
last=None
for i in range(6):
    time.sleep(25)
    ws=rpc_call("get_wps_status", {}); st=rpc_call("get_onbd_code", {})
    codes = st.get("code") if isinstance(st,dict) else st
    line="wps=%s onbdcode=%s"%(json.dumps([(e.get("mac"),e.get("status")) for e in ws.get("wpslist",[])] if isinstance(ws,dict) else []), codes)
    if line!=last: print(time.strftime("%H:%M:%S"), line); last=line

print("== [4] retry add_nodes (info may now be set) ==")
try:
    r=rpc_call("add_nodes", {"maclist":["MAC_17","MAC_24"]})
    print("add_nodes ->", json.dumps(r)[:200])
except Exception as e:
    print("add_nodes EXC:", str(e)[:100])
print(bsh("sleep 3; tail -n 20 /var/log/gl-mesh | grep -aE 'cntr_add_node|add nodes|adding agent|scan finished|join|onbd'", t=40))

print("== [5] onbd-code values in gl-mesh log (since %d) ==" % before)
print(bsh("sed -n '%d,$p' /var/log/gl-mesh 2>/dev/null | grep -aiE 'onbd_code|onboard.*code|pairing' | tail -8" % (before+1), t=40))
b.close()
print("DONE")


