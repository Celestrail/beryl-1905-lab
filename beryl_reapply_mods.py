"""Re-apply the Beryl EasyMesh vendor-unlock mods after reboot (recovered from archive:
beryl_enable_onboard.py + beryl_snatch.py + beryl_revert_njc.py values)."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()

def show(name, cmd, to=30):
    rc, out, err = b.run(cmd, timeout=to)
    print("==== %s (rc=%d) ====" % (name, rc))
    if out.strip():
        print(out[:2000])
    if err.strip():
        print("ERR:", err[:200])
    print()
    return out

# 1) what survived the reboot?
show("uci gl-mesh (post-boot)", "uci show gl-mesh 2>/dev/null")
show("uci prplmesh onboarding lines", "uci show prplmesh 2>/dev/null | grep -iE 'onboarding|operational|onbd|node' | head -20")

# 2) backup, then re-apply the full cheat
show("backup", "cp -a /etc/config/gl-mesh /etc/config/gl-mesh.bak.$(date +%s 2>/dev/null || echo 1); ls -la /etc/config/gl-mesh* 2>/dev/null | tail -4")
show("re-apply mods",
     "uci set gl-mesh.@base[0].enabled=1; "
     "uci set gl-mesh.@base[0].onboard=1; "
     "uci set gl-mesh.@base[0].new_join_confirmed=1; "
     "uci set prplmesh.config.onboarding=1; "
     "uci set prplmesh.config.operational=1; "
     "uci commit gl-mesh; uci commit prplmesh; "
     "/etc/init.d/gl-mesh restart; sleep 4; echo re-applied+restarted")

# 3) verify
show("verify uci", "uci get gl-mesh.@base[0].enabled; uci get gl-mesh.@base[0].onboard; uci get gl-mesh.@base[0].new_join_confirmed; uci get prplmesh.config.onboarding; uci get prplmesh.config.operational")
show("procs", "ps wwww 2>/dev/null | grep -Ei 'i1905d|gl-mesh|wld' | grep -v grep")

# 4) mesh state back up?
import gl_router as G, hashlib, json
time_sleep = __import__("time").sleep
time_sleep(10)
try:
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
    st = q("mesh", "get_status"); s = (st.get("status") if isinstance(st, dict) else st)
    print("mesh.get_status: scan=%s node_add=%s" % (s.get("onbd_scan_status"), s.get("node_add_status")))
    print("onbd code:", json.dumps(q("mesh", "get_onbd_code")))
    print("wpslist:", json.dumps(q("mesh", "get_wps_status")))
except Exception as e:
    print("mesh state read err:", str(e)[:120])

b.close()
print("DONE - mods re-applied")

