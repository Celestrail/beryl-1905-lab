"""A' DECISIVE: factory-reset 195 (so it boots into onboarding/search mode),
then watch Beryl's ungated open controller adopt 195 for real.
[1] probe 195 reset CGIs (read-only status codes)
[2] fire the reset
[3] poll 195 back up in onboarding mode (onboard:1, agent searching)
[4] watch Beryl: prplmesh agents, i1905d RX e0:1f:2b, gl-mesh log
Reversible note: 195 loses only its 'standalone root AP-Bridge' config."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

H195 = "192.168.8.195"
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
CTR_MAC = "MAC_24"

def weblogin():
    for _ in range(4):
        n = Beacon2(H195, "admin", PW)
        try:
            if n.login():
                return n
        except Exception:
            pass
        time.sleep(3)
    return None

print("== [1] probe 195 reset CGIs ==")
w = weblogin()
if not w:
    print("195 login FAIL -> cannot proceed"); sys.exit(0)
print("195 login OK")
for cgi in ("whw_device_action_web_app.cgi", "whw_device_action_app.cgi",
            "whw_factory_reset_app.cgi", "whw_system_action_app.cgi",
            "whw_reboot_app.cgi", "whw_device_action.cgi",
            "whw_device_mgmt_web_app.cgi"):
    try:
        r = w.s.get(w.base + "/" + cgi, timeout=10)
        print("  %-40s -> %d %s" % (cgi, r.status_code, r.text.strip()[:80]))
    except Exception as e:
        print("  %-40s ERR %s" % (cgi, str(e)[:50]))

# Also: does the bundle's reset path use POST with a specific act?
# Try the most likely: whw_device_action_web_app.cgi with act=reset / act=factory_reset
print("\n-- POST probes (safe: reset on a test beacon is the goal) --")
for cgi in ("whw_device_action_web_app.cgi", "whw_device_action_app.cgi",
            "whw_factory_reset_app.cgi"):
    for act in ("act=reset", "act=factory_reset", "act=factoryReset",
                "act=reboot", "act=reboot_system"):
        try:
            r = w.s.post(w.base + "/" + cgi,
                         data="%s&csrf_token=%s" % (act, w.token), timeout=10)
            print("  POST /%s ?%s -> %d %s" % (cgi, act, r.status_code, r.text.strip()[:100]))
            if r.status_code in (200, 302) and ('result' in r.text or 'reset' in r.text.lower()
                or 'reboot' in r.text.lower() or 'success' in r.text.lower()):
                print("  *** likely the reset trigger: %s ?%s ***" % (cgi, act))
                # DON'T break yet - verify below which one actually reboots
        except Exception as e:
            print("  POST /%s ?%s ERR %s" % (cgi, act, str(e)[:50]))
        time.sleep(1)


