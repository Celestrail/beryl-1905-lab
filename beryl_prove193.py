"""Prove 193's post-reset identity: find its Beryl-DHCP v4, then read its Nokia workMode/root state.
   Distinguishes 'still booting' vs 'came back as standalone route-mode root'. Bounded commands.
"""
import os, sys, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa
from nokia_beacon2 import Beacon2  # noqa

b = BerylSSH()
PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

def run(name, cmd, timeout=30):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:150])
    print()
    return out

# 1) find 193's current v4: Beryl ARP/lease for ac:8f:a9 (the physical MAC) + full /24 sweep for its lease
run("arp193", "ip -o neigh 2>/dev/null | grep -i 'MAC_17'")
run("sweep",
    "for o in $(seq 1 254); do ip=192.168.8.$o; "
    "if ping -c1 -W0.2 $ip >/dev/null 2>&1; then echo LIVE $ip; fi; done; echo sweep-done")

# 2) Now try the two most likely management addresses (its old .193, and any live sweep hit we saw)
for cand in ["192.168.8.193", "192.168.8.194", "192.168.8.198", "192.168.8.199"]:
    try:
        n = Beacon2(cand, "admin", PASS)
        r = n.login()
        if n.sid:
            wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode")
            rt = n.get("main_web_app.cgi")
            onb = rt.get("IS_AP_BRIDGE_MODE") if isinstance(rt, dict) else None
            print("==== Nokia login at %s (sid=%s) ====" % (cand, n.sid[:8]))
            print("workMode:", json.dumps(wm))
            print("IS_AP_BRIDGE_MODE:", onb, " gwmodel:", rt.get("gwmodel") if isinstance(rt, dict) else "?")
            print(">> this is 193's management address")
            break
    except Exception as e:  # noqa: BLE001
        print("  %s : no Nokia mgmt (%s)" % (cand, type(e).__name__))

# 3) Beryl i1905 association log lines specifically for 193's AL/physical MAC
run("i1905_log", "logread 2>/dev/null | grep -iE 'ac:8f:a9:fa:82|ieee1905|i1905' | tail -20")

b.close()


