"""193 reaction check after user added ALCLB2PC0001 / MAC_29:
 - beacon table: new entry present? state? (NotDetected / probing / online)
 - root_info + is_rgwSerialNo: has it re-elected?
 - workMode
 - Beryl i1905d: any ac:8f:a9 frames now?
 - PC wire (Ethernet 4): is 193 unicasting to the PC MAC / new BSGS activity?"""
import os, sys, json, time, re
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

def fresh():
    for _ in range(4):
        n = Beacon2("192.168.8.193", "admin", P)
        try:
            if n.login():
                return n
        except Exception:
            pass
        time.sleep(3)
    return None

n = fresh()
if not n:
    print("193 UI unreachable - try .199/.18.1?")
    for h in ["192.168.8.199", "192.168.18.1"]:
        n = Beacon2(h, "admin", P)
        try:
            if n.login():
                print("reached 193 UI at", h)
                break
        except Exception:
            continue
        n = None
    if not n:
        sys.exit(1)

try:
    wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
    print("193 workMode:", wm)
    ms = n.get("mesh_status_web_app.cgi")
    print("beacon_detail:", json.dumps(ms.get("beacon_detail"), indent=1))
    print("root_info:", json.dumps(ms.get("root_info")))
    print("is_rgwSerialNo:", json.dumps(ms.get("is_rgwSerialNo")))
    print("beaconEntries:", json.dumps(ms.get("beaconEntries")))
except Exception as ex:
    print("193 read ERR:", str(ex)[:100])

b = BerylSSH()
rc, out, _ = b.run("grep -ac -iE 'ac:8f:a9' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)
print("Beryl i1905d 193 frames:", out.strip())
rc, out, _ = b.run("cat /tmp/dhcp.leases 2>/dev/null | grep -i 'ac:8f:a9' || echo NONE", timeout=15)
print("193 Beryl leases:", out.strip())
b.close()
print("DONE")


