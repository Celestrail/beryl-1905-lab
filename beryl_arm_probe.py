"""ARM BERYL AS THE HUNTER: put beacon serials into i1905d allowlist, search eth+wifi, new_join_confirmed=1, leave it hanging.
Step A: probe - dump the i1905d/GL config files + any allowlist mechanism so we edit the right one."""
import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

SERIALS = ["ALCLB2A55934", "ALCLB2B28282", "ALCLB2PC0001"]   # 195, 193, PC
MACS = {"195": "MAC_24", "193": "MAC_17", "pc": "MAC_22"}

b = BerylSSH()

print("========== [A1] config files on disk ==========")
rc, out, _ = b.run(
    "ls -la /etc/i1905d.conf /etc/config/i1905d /etc/i1905d*.json /etc/gl-mesh* 2>/dev/null; "
    "echo ---; cat /etc/i1905d.conf 2>/dev/null | head -80; "
    "echo ---prplmesh---; cat /etc/config/prplmesh 2>/dev/null | head -40",
    timeout=30)
print(out or "(none of those files exist)")

print("========== [A2] gl-mesh uci (full) ==========")
rc, out, _ = b.run("uci show gl-mesh 2>/dev/null", timeout=20)
print(out or "(none)")

print("========== [A3] allowlist mechanism in the lua tree ==========")
rc, out, _ = b.run(
    "grep -rniE 'whitelist|white_list|allowlist|allow_list|encrypted_mac|serial.*=|join_conf' /usr/lib/lua/gl/ 2>/dev/null | head -30; "
    "echo ---utils-vendor---; "
    "grep -aniE 'whitelist|allow|serial|join' /usr/lib/lua/gl/mesh/utils-vendor*.lua 2>/dev/null | head -20",
    timeout=40)
print(out or "(no allowlist refs in gl lua)")

print("========== [A4] i1905d running state + log tail ==========")
rc, out, _ = b.run(
    "service gl-mesh running 2>/dev/null; ps -w | grep -iE 'i1905d|gl-mesh' | grep -v grep; "
    "echo ---log-tail---; tail -8 /var/log/i1905d.log 2>/dev/null",
    timeout=30)
print(out or "(nothing)")

print("========== [A5] mesh.get_status + wpslist (what it's hunting now) ==========")
try:
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
    def call(func, params=None):
        r = G.rpc("call", [sid, "mesh", func, params or {}])
        return r.get("result", r.get("error"))
    st = call("get_status")
    print("mesh.get_status:", json.dumps(st)[:400])
    ws = call("get_wps_status")
    print("mesh.get_wps_status:", json.dumps(ws)[:600])
except Exception as e:
    print("RPC ERR", str(e)[:120])

print("========== [A6] wifi: which radios on Beryl, i1905d visible on which iface ==========")
rc, out, _ = b.run(
    "iw dev 2>/dev/null; echo ---; uci show wireless 2>/dev/null | grep -E 'interface|disabled' | head -20; "
    "echo ---ifaces---; ip -br link | grep -viE 'lo:|docker'",
    timeout=30)
print(out or "(none)")

b.close()
print("DONE-A")


