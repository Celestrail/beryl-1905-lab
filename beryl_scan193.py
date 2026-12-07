"""1) confirm 195 health on Beryl post-swap; 2) exact onboardingStatus/scanButton CGI names; 3) fire 193's scan."""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

# 1) 195 health: does Beryl still show 195's radios + clients?
b = BerylSSH()
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | awk '/e0:1f:2b/{f=1} f{print} f&&/Device\\[3/{exit}'", timeout=25)
lines = out.strip().splitlines()
clients = sum(1 for l in lines if "CLIENT" in l and "CLIENT[" in l and "name:" in l and "b3:81" not in l)
print("195 on Beryl: lines=%d client-entries=%d" % (len(lines), clients))
for l in lines[:6]:
    print("   ", l)

# 193 radios + lease + GL wpslist quick
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | awk '/ac:8f:a9/{f=1} f{print} f&&/Device\\[/&&!/ac:8f:a9/{exit}' | head -6", timeout=25)
print("\n193 block on Beryl:\n" + (out.strip() or "(bare)"))
b.close()

# 2) exact CGI names for onboarding/scan in the capabilities dump
d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "capabilities.json")))
flat = json.dumps(d)
names = set(re.findall(r'"([a-z0-9_]*onboard[a-z0-9_]*\.cgi[^"]*)"', flat, re.I))
names |= set(re.findall(r'"([a-z0-9_]*scan[a-z0-9_]*\.cgi[^"]*)"', flat, re.I))
print("\nonboard/scan CGI names:", sorted(names) or "(none found — will grep raw)")
if not names:
    for m in re.finditer(r'onboardingStatus|scanButton', flat):
        print("   ctx:", flat[max(0, m.start()-150):m.end()+150].replace("\n", " ")[:300])

# 3) fire 193's onboarding scan (read its current onboarding status first)
n = Beacon2("192.168.18.1", "admin", PASS)
if n.login():
    for ep in ["onboarding_status_web_app.cgi", "onboarding_status_web_app.cgi?status", "onboarding_status_web_app.cgi?scan"]:
        try:
            r = n.get(ep)
            print("\n%s ->" % ep, json.dumps(r)[:300])
        except Exception as ex:
            print("\n%s -> ERR %s" % (ep, str(ex)[:80]))
else:
    print("193 18.1 login failed")

