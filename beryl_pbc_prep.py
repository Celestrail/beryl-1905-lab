"""Re-arm Beryl onboarding state + verify 195 i1905d activity before the PBC drive.
 [A] Beryl: re-assert new_join_confirmed=1 + onboard=1 (post-restart RAM revert check), restart gl-mesh,
     confirm 'i1905d is ready' + mesh_node whitelist still populated + fresh onbd_code
 [B] 195: i1905d process running? log tail? config onboarding flag? (SSH root same pw as notes)
"""
import os, sys, json, hashlib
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

print("== [A] Beryl re-arm ==")
print("pre: njc=%s onboard=%s" % (bsh("uci -q get gl-mesh.@base[0].new_join_confirmed"), bsh("uci -q get gl-mesh.@base[0].onboard")))
bsh("uci set gl-mesh.@base[0].new_join_confirmed=1; uci set gl-mesh.@base[0].onboard=1; uci commit gl-mesh; "
    "/etc/init.d/gl-mesh restart 2>/dev/null; sleep 10; /etc/init.d/i1905d restart 2>/dev/null; sleep 4; "
    "echo njc=$(uci -q get gl-mesh.@base[0].new_join_confirmed) onboard=$(uci -q get gl-mesh.@base[0].onboard) "
    "gpmesh=$(pidof gl-mesh) i1905d=$(pidof i1905d); "
    "grep -a 'i1905d is ready' /var/log/gl-mesh | tail -1", t=90)
print(bsh("cat /proc/gl-black_white_list/mesh_node", t=30))
print(bsh("grep -a 'cntr has no pubkey' /var/log/gl-mesh | tail -2", t=30))

def brpc(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))
print("code:", json.dumps(brpc("get_onbd_code", {})))
ws = brpc("get_wps_status", {})
print("wpslist:", json.dumps([(e.get("mac"),e.get("status")) for e in ws.get("wpslist",[]) if isinstance(e,dict)]))

print("== [B] 195 i1905d state ==")
# 195 is Nokia WiFi Beacon 2 = GL.iNet AX2200 OEM; same SSH creds per notes
N195 = BerylSSH.__new__(BerylSSH)  # reuse class, different host
import paramiko
N195.host = "192.168.8.195"; N195.user = "root"; N195.password = os.environ.get("GLPW","__GLPW__"); N195.port = 22
N195.client = None
try:
    N195.connect(timeout=12)
    def nsh(cmd, t=60):
        rc, out, err = N195.run(cmd, timeout=t)
        return out if out.strip() else "(empty)"
    print("model:", nsh("cat /etc/openwrt_release 2>/dev/null | head -2; command -v /usr/bin/eco >/dev/null && echo eco-present; cat /usr/bin/mods/amxb/amx-cli.conf 2>/dev/null | head -2", t=30))
    print("i1905d pid:", nsh("pidof i1905d || echo NONE", t=20))
    print("gl-mesh pid:", nsh("pidof gl-mesh || echo NONE", t=20))
    print("i1905d log tail:", nsh("tail -n 20 /var/log/i1905d.log 2>/dev/null || ls /var/log/", t=30))
    print("mesh config:", nsh("cat /etc/config/gl-mesh 2>/dev/null | head -30 || ls /etc/config/", t=30))
    print("gl-mesh log tail:", nsh("tail -n 15 /var/log/gl-mesh 2>/dev/null", t=30))
    N195.close()
except Exception as e:
    print("195 SSH FAIL:", str(e)[:200])
b.close()
print("DONE")

