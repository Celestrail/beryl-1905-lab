"""Check 193's reset/factory capability state: can a lock-clearing reset be triggered
headlessly via UI (restore_glb / deep_factory authorized?), or is it gated?"""
import os, sys, json, time, re
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
host, user, pw = "192.168.18.1", "admin", os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

def fresh():
    for _ in range(3):
        n = Beacon2(host, user, pw)
        try:
            if n.login():
                return n
        except Exception:
            pass
        time.sleep(3)
    return None

def find(o, key):
    out = []
    def rec(x):
        if isinstance(x, dict):
            for k,v in x.items():
                if k.lower()==key.lower(): out.append((k,v))
                rec(v)
        elif isinstance(x, list):
            for it in x: rec(it)
    rec(o); return out

cap = None
for _ in range(6):
    m = fresh()
    if not m: time.sleep(3); continue
    try:
        cap = m.get("capabilities_status_web_app.cgi")
        if cap and "authorizedcgi" in json.dumps(cap): break
    except Exception:
        time.sleep(4)
if not cap:
    print("capabilities unreachable"); sys.exit(0)

full = json.dumps(cap, default=str)
print("==== reset/factory-related authorized CGIs ====")
for m in sorted(set(re.findall(r'"([a-zA-Z_0-9?&=.-]*web_app\.cgi[^"]*)"', full))):
    if re.search(r"restore|factory|reset|reboot|deep_factory", m, re.I):
        print("  ", m)

# explicit capability flags if present
for key in ["deepFactoryReset","factoryDefaultButton","rebootButton","glbRestore","restoreGlb","resetFactory"]:
    hits = find(cap, key)
    for k,v in hits:
        print("flag %-18s = %s" % (key, json.dumps(v)[:150]))

# what does the restore cgi say is available?
for q in ["?restore_glb", "?deep_factory"]:
    m = fresh()
    if not m: print(q, "no session"); continue
    try:
        r = m.s.get(m.base + "/restore_web_app.cgi" + q, timeout=15)
        print("restore %s -> %s : %s" % (q, r.status_code, r.text.strip()[:160]))
    except Exception as ex:
        print("restore %s ERR %s" % (q, str(ex)[:50]))
    time.sleep(2)
print("DONE")

