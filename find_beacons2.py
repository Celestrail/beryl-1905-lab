"""Dump all Beryl clients; highlight Nokia / gateway-looking devices."""
import os, sys, json, hashlib
sys.path.insert(0, '.')
import gl_router as G

ch = G.rpc("challenge", {"username": "root"})["result"]
crypt = G.sha256_crypt(os.environ["GLPW"], ch["salt"])
h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]

r = G.rpc("call", [sid, "clients", "get_list", {}])
clients = r["result"]["clients"]
print("total clients:", len(clients))
print()
for c in clients:
    name = c.get("name", "")
    alias = c.get("alias", "")
    ip = c.get("ip", "")
    mac = c.get("mac", "")
    on = c.get("online")
    iface = c.get("iface", "")
    blob = (name + " " + alias).lower()
    if "nokia" in blob or "beacon" in blob or "3121" in blob or "aap" in blob or "g-" in blob.lower():
        print("*** %s | %s | %s | %s | %s | online=%s" % (name, alias, ip, mac, iface, on))
print()
print("--- all device names ---")
for c in clients:
    print("%-28s %-18s %-16s %-20s %s" % (c.get("name",""), c.get("alias",""),
          c.get("ip",""), c.get("mac",""), "ON" if c.get("online") else "off"))
