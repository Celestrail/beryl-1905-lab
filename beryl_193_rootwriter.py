"""Fetch 193's own main.js and extract the ROOT-pointer / RGW-serial WRITER + exact
params (I've only used mesh_web_app.cgi?add for *beacons*; I need the call that
sets root_info.RootMacAddress / is_rgwSerialNo off self). Also find 'join'/root-select."""
import os, sys, re, json
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

n = Beacon2("192.168.18.1", "admin", P)
if not n.login():
    print("193 login failed - it may be off .18.1 now; trying .193/.8.193")
    for h in ["192.168.8.193", "192.168.193"]:
        try:
            n = Beacon2(h, "admin", P)
            if n.login():
                print("login OK at", h); break
        except Exception:
            pass

# pull index to get the main bundle name + asset root
try:
    idx = n.s.get(n.base + "/web_whw/", verify=False, timeout=15).text
    m = re.search(r'main\.([a-f0-9]{16})\.js', idx)
    mainname = ("main." + m.group(1) + ".js") if m else None
    print("asset root /web_whw/ | main bundle:", mainname)
except Exception as ex:
    print("index err", str(ex)[:60])

# fetch main.js from the asset root
raw = b""
for cand in (["/web_whw/" + mainname] if mainname else []) + ["/main.d55f48477b4a6570.js"]:
    try:
        r = n.s.get(n.base + cand, verify=False, timeout=20)
        if r.status_code == 200 and len(r.content) > 100000:
            raw = r.content; print("main.js via", cand, "len", len(raw)); break
    except Exception as ex:
        print("fetch", cand, "ERR", str(ex)[:50])
if not raw:
    print("no main.js fetched - abort"); sys.exit(1)

def hits(kw, cap=6, c=200):
    out = []
    for m in re.finditer(re.escape(kw.encode()), raw):
        i = m.start()
        out.append(re.sub(rb"[^ -~]", b".", raw[max(0,i-140):i+c]).decode(errors="replace"))
        if len(out) >= cap: break
    return out

for kw in ["rootalias", "set_root", "setRoot", "RGW_serial", "rgwSerial", "is_rgwSerialNo",
           "setRgw", "set_rgw", "joinBeacon", "join_root", "selectRoot", "rootBeacon",
           "set_root_serial", "setRootSerial", "makeRoot", "become_root", "ap_mode", "set_mode"]:
    h = hits(kw)
    if h:
        print("\n########## %s (%d) ##########" % (kw, len(h)))
        for x in h[:4]:
            print("   ", x[:300])
print("\nDONE")

