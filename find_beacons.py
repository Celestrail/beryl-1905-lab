"""List Beryl clients/ARP table to locate the downstream Nokia beacons."""
import os, sys, json, hashlib
sys.path.insert(0, '.')
import gl_router as G

ch = G.rpc("challenge", {"username": "root"})["result"]
crypt = G.sha256_crypt(os.environ["GLPW"], ch["salt"])
h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]

for mod, meth in [("clients", "get_list"), ("clients", "get_status"),
                  ("lan", "get_clients"), ("system", "get_status")]:
    r = G.rpc("call", [sid, mod, meth, {}])
    res = r.get("result", r.get("error"))
    print("== %s.%s ==" % (mod, meth))
    print(json.dumps(res, indent=1)[:3000])
    print()
