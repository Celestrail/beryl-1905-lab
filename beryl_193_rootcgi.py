"""Intercept 193's 'set up network' root-change from its own web UI (same CGI the Nokia
app drives). Find the call that SELECTS/SETS the root (vs just adding a beacon), its
params, and the onboarding/join flow. Dump main.js sections around: root, onboard, join,
set_mesh_info, beacon, rgwSerial, 'makeRoot', 'selectRoot'."""
import os, sys, re, time, json
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

# fetch main.js (retry-fresh, it's flaky)
js = None
for _ in range(6):
    n = Beacon2("192.168.8.193","admin",P)
    try:
        if n.login():
            r = n.s.get(n.base + "/web_whw/main.d55f48477b4a6570.js", timeout=30)
            if r.status_code==200:
                js = r.text; break
    except Exception:
        pass
    time.sleep(4)
if not js:
    print("main.js not fetched - 193 UI maybe down"); sys.exit(0)
print("main.js len:", len(js))

def hunt(kw, ctx=260, maxhits=5):
    print("\n########## %s ##########" % kw)
    c=0
    for m in re.finditer(re.escape(kw), js):
        i=m.start()
        print("  ...%s..." % js[max(0,i-ctx):i+ctx].replace("\n"," ")[:ctx*2+40])
        c+=1
        if c>=maxhits: break
    if c==0:
        print("  (no match)")

# root / onboarding / join / beacon-role keywords (case-insensitive via alternation)
for kw in ["makeRoot","selectRoot","setRoot","root","onboard","onBoard","joinMesh",
           "join","set_mesh_info","beacon","rgwSerial","isRoot","ROOT","reRoot","rootMode"]:
    if kw.lower() in ("","root"):
        continue
    hunt(kw, 220, 4)

# the beacon-add payload builder: find setMeshInfo( / addBeacon( call arg shapes
print("\n########## setMeshInfo / add call shapes ##########")
for m in re.finditer(r"setMeshInfo\(|addBeacon\(|deleteMeshApInfo\(|onboard\(", js):
    i=m.start()
    print("  ", js[max(0,i-120):i+260].replace("\n"," ")[:380])
# beacon object fields
for m in re.finditer(r"\{[^{}]*[Ss]erial[Nn]umber[^{}]*\}", js):
    s=m.group(0)
    if len(s)<200:
        print("  beacon-obj:", s[:200])
print("\nDONE")

