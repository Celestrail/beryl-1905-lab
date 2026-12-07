"""Robust: locate 193's UI across all candidate addresses (short timeouts),
fetch main.js, and extract the root-pointer / RGW-serial WRITER CGI + exact
params so I can point root off self-ROOT -> random beacon -> agent -> Beryl snatches."""
import os, sys, re, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

CANDS = ["192.168.18.1", "192.168.8.193", "192.168.18.193", "192.168.8.199", "192.168.8.199"]
n = None; HOST = None
for host in CANDS:
    try:
        c = Beacon2(host, "admin", P)
        c.s.timeout = 8
        if c.login():
            n, HOST = c, host
            print("193 UI login OK at", host)
            break
    except Exception as ex:
        print("%s : %s" % (host, str(ex)[:45]))
if not n:
    print("\n193 UI unreachable everywhere - it may be off-Beryl-LAN now or mid-reboot.")
    print("(mode writers still reachable via last-known host? No - all 5 timed out.)")
    sys.exit(1)

# confirm live state
try:
    wm = n.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode")
    st = n.get("mesh_status_web_app.cgi")
    print("workMode=%s root=%s is_rgw=%s beacons=%d" % (
        wm, json.dumps(st.get("root_info")), json.dumps(st.get("is_rgwSerialNo")),
        len(st.get("beacon_detail") or [])))
except Exception as ex:
    print("status read ERR", str(ex)[:60])

# find the main bundle name from the asset root
idx = n.s.get(n.base + "/web_whw/", timeout=12).text if n.s else ""
m = re.search(r'main\.([a-f0-9]{16})\.js', idx)
mainname = ("main." + m.group(1) + ".js") if m else None
print("main bundle:", mainname)

raw = b""
for cand in (["/web_whw/" + mainname] if mainname else []) + ["/main.d55f48477b4a6570.js",
         "/main." + (m.group(1) if m else "d55f48477b4a6570") + ".js"]:
    try:
        r = n.s.get(n.base + cand, timeout=20)
        if r.status_code == 200 and len(r.content) > 100000:
            raw = r.content; print("main.js via", cand, "len", len(raw)); break
    except Exception as ex:
        print("fetch", cand, "ERR", str(ex)[:50])
if not raw:
    print("no main.js - abort"); sys.exit(1)

def hits(kw, cap=4, c=200):
    out = []
    for mm in re.finditer(re.escape(kw.encode()), raw):
        i = mm.start()
        out.append(re.sub(rb"[^ -~]", b".", raw[max(0,i-150):i+c]).decode(errors="replace"))
        if len(out) >= cap: break
    return out

for kw in ["rootalias","set_root","setRoot","rgwSerial","is_rgwSerialNo","setRgw","set_rgw",
          "joinBeacon","selectRoot","rootBeacon","set_root_serial","setRootSerial","makeRoot",
          "become_root","ap_mode","set_mode","RGW_SERIAL","RootMacAddress","set_root_info"]:
    h = hits(kw)
    if h:
        print("\n#### %s (%d)" % (kw, len(h)))
        for x in h[:3]:
            print("   ", x[:280])
print("DONE")

