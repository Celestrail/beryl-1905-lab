"""Re-poll Beryl WPS list for 193; arm onboarding via mesh.set_onboard_code / set_config. 193 yellow, 195 untouched."""
import os, sys, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gl_router as G

G.login("root", os.environ.get("GLPW", "__GLPW__"))
ch = G.rpc("challenge", {"username": "root"})["result"]
crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]

def call(func, params=None):
    r = G.rpc("call", [sid, "mesh", func, params or {}])
    if "error" in r:
        return {"_err": r["error"]}
    return r.get("result", r)

def wpslist():
    r = call("get_wps_status")
    wl = r.get("wpslist", []) if isinstance(r, dict) else []
    return [(e.get("mac"), e.get("node_name"), e.get("status")) for e in wl]

print("=== wpslist before arming ===")
for row in wpslist():
    print("  ", row)

# 193 present? (its AL MAC family ac:8f:a9 or physical)
present = any("ac:8f:a9" in m or "82:61" in m for m, _, _ in wpslist())
print("193 in candidate list:", present)
print()

# Try to arm onboarding: set_onboard_code with plausible shapes
for shape in [{}, {"code": "1234"}, {"enabled": 1}, {"onboard": 1}, {"code": "9783"}]:
    r = call("set_onboard_code", shape)
    print("set_onboard_code %s -> %s" % (json.dumps(shape), json.dumps(r)[:160]))
    print()

# try set_config to start onboarding/wps
for shape in [{"enabled": 1, "onboard": 1, "mode": "controller"}, {"onboard": 1}, {"wps": 1}, {"start_wps": 1}]:
    r = call("set_config", shape)
    print("set_config %s -> %s" % (json.dumps(shape), json.dumps(r)[:160]))
    print()

# final wpslist + onboarding status
print("=== onbd status after ===")
st = call("get_status")
if isinstance(st, dict):
    print("onbd_scan_status:", st.get("onbd_scan_status"), "| node_add_status:", st.get("node_add_status"),
          "| onbd_code:", st.get("onbd_code"), "| wps:", st.get("wps"))
print("=== wpslist after ===")
for row in wpslist():
    print("  ", row)

