"""Determine 193's post-reset mode. It has no .8.x v4; check the Nokia private mgmt subnets + deep vs plain reset.
   Read-only. Do NOT touch 195 (PC hangs off it).
"""
import os, sys
import requests, urllib3
urllib3.disable_warnings()
PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

from nokia_beacon2 import Beacon2  # noqa

# Candidate private mgmt addresses a standalone route-mode Nokia beacon would answer on.
cands = ["192.168.18.1", "192.168.1.1", "192.168.0.1", "192.168.2.1"]
for host in cands:
    try:
        r = requests.get("https://%s:443/main_web_app.cgi" % host, timeout=2, verify=False)
        print("%s: HTTP %s" % (host, r.status_code))
    except Exception as e:  # noqa: BLE001
        print("%s: unreachable (%s)" % (host, type(e).__name__))
    if host == "192.168.18.1":
        # if it answers, log in and read its actual mode + which subnet its mgmt side is on
        try:
            n = Beacon2(host, "admin", PASS)
            n.login()
            if n.sid:
                rt = n.get("main_web_app.cgi")
                wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode")
                lw = n.get("lan_ipv4_status_web_app.cgi")
                print("  login OK")
                print("  gwmodel:", rt.get("gwmodel") if isinstance(rt, dict) else "?")
                print("  workMode:", wm)
                try:
                    print("  mgmt LAN ip:", lw.get("ipv4_intf", {}).get("IPInterfaceIPAddress"))
                except Exception:
                    pass
        except Exception as e:  # noqa: BLE001
            print("  18.1 login: %s" % type(e).__name__)

