"""Deep factory reset 193 (repoint it off operator self-ROOT):
 1) login at current host (scan candidates)
 2) fire restore_web_app.cgi?deep_factory - candidate payloads, record accept/refuse
 3) wait up to 3 min for UI back (193 reboots into factory-default)
 4) read: is_rgwSerialNo emptied? workMode? root_info?
"""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

def get_n(host):
    n = Beacon2(host, "admin", P)
    return n if n.login() else None

n, HOST = None, None
for h in ["192.168.8.193", "192.168.18.1", "192.168.8.199"]:
    try:
        n = get_n(h)
    except Exception:
        n = None
    if n:
        HOST = h; break
if not n:
    print("193 UI unreachable on all candidates - abort"); sys.exit(1)
print("login at", HOST, "| base", n.base)
BASE = n.base

def try_reset(label, url, body=None, hdr=None):
    try:
        if body is not None:
            r = n.s.post(BASE + "/" + url, data=body, headers=hdr, timeout=30) if hdr \
                else n.s.post(BASE + "/" + url, data=body, timeout=30)
        else:
            r = n.s.get(BASE + "/" + url, timeout=30)
        print("RESET [%s] -> %s : %s" % (label, r.status_code, r.text.strip()[:150]))
        return r.status_code == 200 and ("error" not in r.text.lower()[:80])
    except Exception as ex:
        print("RESET [%s] ERR %s" % (label, str(ex)[:70]))
        return False

ok = try_reset("GET bare", "restore_web_app.cgi?deep_factory")
if not ok:
    cands = [
        ("POST act=set", "act=set", None),
        ("POST act=deep_factory", "act=deep_factory", None),
        ("POST act=FactoryReset", "act=FactoryReset", None),
        ("POST act=Reset&Type=deep", "act=Reset&ResetType=deep", None),
        ("POST JSON FactoryReset", json.dumps({"action":"FactoryReset"}), {"Content-Type":"application/json"}),
        ("POST JSON deep_factory", json.dumps({"action":"deep_factory"}), {"Content-Type":"application/json"}),
    ]
    for label, body, hdr in cands:
        ok = try_reset(label, "restore_web_app.cgi?deep_factory", body, hdr)
        if ok:
            break
        time.sleep(2)
    if not ok:
        print("deep_factory writer refused all shapes (likely operator-gated) - record and stop")

print("\nwaiting up to 3 min for 193 to return factory-default...")
state = None
for i in range(18):
    time.sleep(10)
    for h in ["192.168.8.193", "192.168.18.1", "192.168.8.199"]:
        n2 = get_n(h)
        if n2:
            try:
                st = n2.get("mesh_status_web_app.cgi")
                wm = None
                try: wm = n2.get("whw_beacon_mode_app.cgi?getWorkMode").get("workMode")
                except Exception: pass
                state = st
                print("[%ds] UI back at %s: workMode=%s is_rgw=%s root=%s beacons=%d" % (
                    (i+1)*10, h, wm, json.dumps(st.get("is_rgwSerialNo")),
                    json.dumps(st.get("root_info")), len(st.get("beacon_detail") or [])))
            except Exception:
                pass
            break
    if state:
        break
print("FINAL state:", json.dumps(state, default=str)[:400] if state else "UI still down - more boot time needed")
print("DONE")

