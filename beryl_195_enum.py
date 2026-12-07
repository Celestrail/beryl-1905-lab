"""PATH A step: read-only enum discovery on 195 (192.168.8.195).
Lock the joiner workmode value that re-enables onboarding, and the onboard-flag
semantics, so the next pass can fire setWorkMode + zerotouch with confidence."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
H = "192.168.8.195"

def fresh():
    for _ in range(4):
        n = Beacon2(H, "admin", P)
        try:
            if n.login():
                return n
        except Exception:
            pass
        time.sleep(2)
    return None

n = fresh()
if not n:
    print("195 web login FAIL (sticker P=%s...)" % P[:4]); sys.exit(0)
print("195 web login OK; sid:", bool(n.sid))

print("\n== [1] login_app.cgi?chk (identity + onboard flag) ==")
try:
    print(json.dumps(n.get("login_app.cgi?chk"), indent=1)[:600])
except Exception as e:
    print("chk ERR", str(e)[:80])

print("\n== [2] beacon_mode full status (workmode enum + current) ==")
for _ in range(4):
    try:
        full = n.get("whw_beacon_mode_app_status_web_app.cgi")
        print(json.dumps(full, indent=1)[:2000]); break
    except Exception:
        time.sleep(2)

print("\n== [3] current getWorkMode ==")
try:
    print(n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode"))
except Exception as e:
    print("getWorkMode ERR", str(e)[:80])

print("\n== [4] mesh_status (is_rgw, root, onboarding) ==")
try:
    ms = n.get("mesh_status_web_app.cgi")
    print(json.dumps(ms, indent=1)[:1200])
except Exception as e:
    print("mesh_status ERR", str(e)[:80])

n.close() if hasattr(n, "close") else None
print("\nDONE")

