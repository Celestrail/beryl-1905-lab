"""Beryl-side 'snatch': 193 is a PENDING BSGS join (new_join_confirmed=0) that Beryl never confirmed.
Back up gl-mesh, flip new_join_confirmed->1, restart gl-mesh, watch 193 radios + 195 integrity ~3min.
Reversible (restore backup)."""
import sys, os, time, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

PW = os.environ.get("GLPW","__GLPW__")
b = BerylSSH()
def run(l,c,t=30):
    rc,out,err=b.run(c,timeout=t)
    print("==== %s ====" % l); print(out.strip()[:1200] or "(empty)"); print(); return out

run("gl-mesh new_join/onboard BEFORE", "uci show gl-mesh | grep -iE 'new_join|onboard|enabled'")
run("back up gl-mesh", "cp /etc/config/gl-mesh /etc/config/gl-mesh.bak.spoof && echo backed-up")

run("set new_join_confirmed=1 + commit + restart",
    "uci set gl-mesh.@base[0].new_join_confirmed='1'; uci commit gl-mesh; /etc/init.d/gl-mesh restart; sleep 3; echo restarted")

print("=== watching 193 adoption (3 min) ===")
last=None; t0=time.time()
while time.time()-t0 < 180:
    time.sleep(30)
    out = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null", timeout=25)[1]
    import re
    # 193 radio count
    b193 = out[out.find("ac:8f:a9"):] if "ac:8f:a9" in out else ""
    b193 = b193[:b193.find("Device[")] if "Device[" in b193 else b193
    n193 = b193.count("RADIO[")
    c195 = out.count("MAC_24")
    sig = "193radios=%d" % n193
    if sig != last:
        print("[%s] %s" % (time.strftime("%H:%M:%S"), sig)); last=sig
    if n193 >= 2:
        print(">>> 193 RADIOS SYNCED under Beryl")
        break

try:
    G.login("root", PW)
    ch=G.rpc("challenge",{"username":"root"})["result"]; crypt=G.sha256_crypt(PW,ch["salt"])
    h=hashlib.sha256(("root:%s:%s"%(crypt,ch["nonce"])).encode()).hexdigest()
    sid=G.rpc("login",{"username":"root","hash":h})["result"]["sid"]
    r=G.rpc("call",[sid,"mesh","get_wps_status",{}])
    print("GL wpslist:", [(e.get("mac"),e.get("status")) for e in r.get("result",{}).get("wpslist",[])])
except Exception as ex:
    print("GL err:", str(ex)[:80])

run("gl-mesh new_join AFTER", "uci show gl-mesh | grep -iE 'new_join'")
b.close()
print("DONE")


