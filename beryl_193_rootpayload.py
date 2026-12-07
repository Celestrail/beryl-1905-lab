"""Read-only: learn the exact root-re-election payload.
 1) how set_mesh_info (mesh_web_app.cgi?add) builds its JSON (fields: serial/mac/isRoot/role?)
 2) any isRoot writer / ntwtopo setter / 'make root' / delete self-root
 3) the zerotouch AddBeacon shape (already known) - confirm whether web GUI has an isRoot toggle
Then I'll fire the re-elect call in the NEXT step."""
import os, sys, re
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
n = Beacon2("192.168.8.193", "admin", P)
assert n.login(), "193 .193 login failed"

raw = n.s.get(n.base + "/web_whw/main.d55f48477b4a6570.js", timeout=25).content
def hits(kw, cap=5, c=220):
    out = []
    for m in re.finditer(re.escape(kw.encode()), raw):
        i = m.start()
        out.append(re.sub(rb"[^ -~]", b".", raw[max(0,i-180):i+c]).decode(errors="replace"))
        if len(out) >= cap: break
    return out

for kw in [b"isRoot", b"setMeshInfo", b"set_mesh_info", b"mesh_web_app.cgi?add",
           b"ntwtopo", b"SET_NTW", b"set_network", b"BeaconSrn", b"act=AddBeacon",
           b"role:", b"makeRoot", b"delBeacon", b"del_root", b"set_root_serial",
           b"RootSerial", b"rgw_serial", b"beaconRoot", b"selectNetworkMode"]:
    h = hits(kw)
    if h:
        print("\n#### %s (%d)" % (kw.decode(errors='replace'), len(h)))
        for x in h[:3]:
            print("   ", x[:300])
print("\nDONE")

