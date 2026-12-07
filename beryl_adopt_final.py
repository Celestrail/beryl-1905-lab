"""Final adoption check: did Beryl's GL controller sync 193's radios + take authority?"""
import sys, os, json, hashlib, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH
import gl_router as G

PW = os.environ.get("GLPW", "__GLPW__")
b = BerylSSH()

# 1) i1905d: is 193 now a full agent with radios?
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A6 'MAC_17'", timeout=20)
print("=== i1905d conn_map 193 ===")
print(out.strip() or "(193 not fully mapped yet)")

# 2) GL mesh status: wps / node_add / whether 193 is managed
G.login("root", PW)
ch = G.rpc("challenge", {"username": "root"})["result"]
crypt = G.sha256_crypt(PW, ch["salt"])
h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
ms = G.rpc("call", [sid, "mesh", "get_status", {}])
res = ms.get("result", {})
print("\n=== GL mesh.get_status ===")
for k in ["wps", "node_add_status", "onbd_scan_status", "onbd_code"]:
    v = res.get(k)
    print("  %s = %s" % (k, json.dumps(v)[:200] if v else "(empty)"))

# 3) Does Beryl's EasyMesh candidate list now include 193 as adoptable/managed?
wl = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
for e in (wl.get("result", {}).get("wpslist", [])):
    print("   wpslist:", e.get("mac"), e.get("node_name"), "status=", e.get("status"))
b.close()
print("\nDONE")


