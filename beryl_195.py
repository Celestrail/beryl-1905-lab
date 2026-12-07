"""What the Beryl knows about 192.168.8.195 / MAC_24."""
import os, sys, json, hashlib
sys.path.insert(0, ".")
import gl_router as G

ch = G.rpc("challenge", {"username": "root"})["result"]
crypt = G.sha256_crypt(os.environ["GLPW"], ch["salt"])
h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]

def call(mod, func, params=None):
    r = G.rpc("call", [sid, mod, func, params or {}])
    return r.get("result", r)

print("### clients of interest (195 / beacons) ###")
clients = call("clients", "get_list", {}).get("clients", [])
for c in clients:
    ip = c.get("ip", ""); mac = str(c.get("mac", "")).lower()
    if ip in ("192.168.8.195", "192.168.8.193") or mac.startswith("e0:1f:2b") or mac.startswith("ac:8f:a9"):
        print(json.dumps(c, indent=1))

print("\n### dhcp lease list ###")
try:
    print(json.dumps(call("dhcp", "get_lease_list", {}), indent=1)[:1800])
except Exception as e:
    print("ERR", e)

print("\n### lan client list (names/hosts) ###")
try:
    r = call("lan", "get_client_list", {})
    print(json.dumps(r, indent=1)[:1800])
except Exception as e:
    print("ERR", e)

print("\n### arp table ###")
try:
    r = call("lan", "get_arp_list", {})
    for a in (r.get("arp", []) if isinstance(r, dict) else []):
        if "195" in str(a.get("ip", "")) or "193" in str(a.get("ip", "")):
            print(json.dumps(a))
except Exception as e:
    print("ERR", e)

print("\n### wireless station list (is 195 associated?) ###")
try:
    r = call("wireless", "get_station_list", {})
    print(json.dumps(r, indent=1)[:1200])
except Exception as e:
    print("ERR", e)

print("\n### mesh status on Beryl ###")
for f in ["get_status", "get_device_list", "get_setting", "get_mesh_status"]:
    try:
        r = call("mesh", f, {})
        print(f, "->", json.dumps(r)[:400])
    except Exception as e:
        print(f, "ERR", str(e)[:80])

