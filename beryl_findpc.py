"""Find which beacon's LAN port the PC (MAC_29) is cabled to, and both beacons' current servability.
   Read-only. Also test 193's mgmt reachability on all likely private subnets (from PC side).
"""
import os, sys, re
import requests, urllib3, concurrent.futures as cf
urllib3.disable_warnings()
PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
from nokia_beacon2 import Beacon2  # noqa

PC_MAC = "MAC_29"

def clients(host):
    try:
        n = Beacon2(host, "admin", PASS)
        n.login()
        if not n.sid:
            return "login-failed"
        d = n.get("device_home_nw_client_status_web_app.cgi")
        # find any client entry whose MAC == PC_MAC (cabled PC)
        blob = json.dumps(d)
        hit = PC_MAC in blob.lower()
        # grab the ethernet/LAN clients list if present
        lan = d.get("lanhost") or d.get("ethernet_clients") or []
        return {"login": True, "pc_cabled_here": hit, "lan_clients": len(lan),
                "lan_sample": [c for c in (lan if isinstance(lan, list) else [])][:8]}
    except Exception as e:
        return {"error": "%s: %s" % (type(e).__name__, str(e)[:80])}

import json
print("=== 195 (known Beryl agent, PC may be on it) ===")
print(json.dumps(clients("192.168.8.195"), indent=1)[:1500])
print()
print("=== 193 (root/RGW, post-reset) ===")
print(json.dumps(clients("192.168.8.193"), indent=1)[:800])
print()

# 193's mgmt may be on its own private subnet after reset. Sweep the common Nokia private defaults.
print("=== 193 private mgmt sweep (443) ===")
cands = ["192.168.18.1", "192.168.1.1", "192.168.0.1", "192.168.2.1",
         "192.168.8.193", "192.168.8.194", "192.168.8.2", "192.168.8.3"]
def probe(host):
    try:
        r = requests.get("https://%s:443/main_web_app.cgi" % host, timeout=1.5, verify=False)
        return host if r.status_code == 200 else None
    except Exception:
        return None
with cf.ThreadPoolExecutor(max_workers=8) as ex:
    hits = [h for h in ex.map(probe, cands) if h]
print("193 mgmt reachable at:", hits or "(none)")


