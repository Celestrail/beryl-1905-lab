"""Clean up my UCI/ACL pollution + confirm the TRUE gate root (factory-mac store) so the box
is left in a known-clean state. Then report options."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def bsh(cmd, t=50):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] CLEAN: remove both beacons from the ACL list (revert my control-add) ==")
out = bsh("echo '--- control remove ---'; "
          "echo 'remove MAC_17' > /proc/gl-black_white_list/control; "
          "echo 'remove MAC_24' > /proc/gl-black_white_list/control; sleep 1; "
          "echo '--- list after ---'; cat /proc/gl-black_white_list/list; "
          "echo '--- mesh_node after ---'; cat /proc/gl-black_white_list/mesh_node")
print(out)

# also clear any uci white-list entries I added
print("== [2] clear uci white-list entries I added ==")
print(bsh("n=0; for m in MAC_17 MAC_24; do "
          "  uci -q del_list gl-black_white_list.white=$m; n=$((n+1)); done; "
          "uci commit gl-black_white_list 2>/dev/null; echo uci_white_now:; "
          "uci show gl-black_white_list | grep -aiE 'white' ; "
          "echo '--- mesh_node final ---'; cat /proc/gl-black_white_list/mesh_node"))

print("== [3] confirm the TRUE gate root: factory-mac store + how direct_candidate_allowed is fed ==")
print(bsh("echo '--- lfactory encrypted_macs (the factory store) ---'; "
          "/usr/bin/eco -e \"local lf=require('lfactory'); local m=lf.get_encrypted_macs() or {}; print('store_count=', #m)\" 2>/dev/null; "
          "echo '--- is add_node_white_list_runtime_mac gated on that store? (strings) ---'; "
          "strings /usr/sbin/gl-mesh 2>/dev/null | grep -aiE 'add_node_white_list|factory_mac|direct_candidat|known_factory|in_factory' | head; "
          "echo '--- where is the factory/preconfig node store on disk? ---'; "
          "ls -la /etc/amx/device-info/ 2>/dev/null; "
          "find /etc/amx /etc/glinet /var/lib -maxdepth 2 -iname '*preconfig*' -o -iname '*factory*' -o -iname '*node*' 2>/dev/null | grep -aiE 'json|db|lua|xml' | head"))

print("== [4] is the onboarding gate actually a uci option I can set? (final check of gl-mesh uci keys) ==")
print(bsh("echo 'all gl-mesh uci keys:'; uci show gl-mesh 2>/dev/null; "
          "echo '--- any key mentioning candidate/direct/allow/accept/whitelist/precfg ---'; "
          "uci show gl-mesh 2>/dev/null | grep -aiE 'candidat|direct|allow|accept|white|precfg|preconf'"))

print("== [4b] Beryl exact firmware version string (GL cloud RPC) ==")
import hashlib, json
import gl_router as G
G.login("root", os.environ.get("GLPW","__GLPW__"))
ch = G.rpc("challenge", {"username":"root"})["result"]
cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
    ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
try:
    for m in ("get_firmware_version","get_software_version","get_device"):
        r = G.rpc("call",[sid,"system",m], timeout=10)
        res = r.get("result") if isinstance(r,dict) else r
        if res: print(m, "->", json.dumps(res)[:300]); break
except Exception as e:
    print("ver rpc err", str(e)[:80])

b.close()
print("DONE")


