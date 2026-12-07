"""Locate 193 properly: it's on Beryl br-lan as 192.168.8.200 (lease MAC_18).
Read-only: reachability, login attempts, onboarding state, which Beryl radio it sits on."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

PW_CANDS = ["__NOKIA_UI_PASS__", "__PSK_CANDIDATE__"]   # 193 sticker P first, then 195's
IP = "192.168.8.200"

b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]

print("== Beryl side: 8.200 reachability + radio association ==")
print("ping 8.200:", bsh("ping -c2 -W1 192.168.8.200 2>/dev/null | grep -ac 'bytes from'") or "no reply")
print("arp:", bsh("cat /proc/net/arp 2>/dev/null | grep -i '8.200' | head -2") or "(none)")
print("-- 193 family MAC on Beryl radios --")
print(bsh("for i in ra0 rax0 rax3; do echo \"### $i\"; iw dev $i station dump 2>/dev/null | grep -aB1 -A4 -iE 'ac:8f:a9' | head -14; done"))
print("-- leases (ac:8f:a9 + e0:1f:2b) --")
print(bsh("cat /tmp/dhcp.leases 2>/dev/null | grep -aiE 'ac:8f:a9|e0:1f:2b' | head -6"))

print("\n== PC side: login 193 @ 8.200 ==")
hit = None
for pw in PW_CANDS:
    try:
        n = Beacon2(IP, "admin", pw)
        ok = False
        for _ in range(2):
            try:
                if n.login():
                    ok = True; break
            except Exception:
                time.sleep(2)
        if ok:
            j = n.get("login_app.cgi?chk") or {}
            wm = (n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode") or {}).get("workMode")
            print("LOGIN OK (pw=%s...): serial=%s onboard=%s workMode=%s gwstatus=%s gwready=%s"
                  % (pw[:4], j.get("gwsnum"), j.get("onboard"), wm, j.get("gwstatus"), j.get("gwready")))
            ms = n.get("mesh_status_web_app.cgi")
            print("root_info:", json.dumps(ms.get("root_info"))[:280])
            print("is_rgwSerialNo:", json.dumps(ms.get("is_rgwSerialNo"))[:150])
            print("beacon_detail:", json.dumps(ms.get("beacon_detail"))[:350])
            hit = (IP, pw, n)
            break
        else:
            print("pw=%s... login FAIL" % pw[:4])
    except Exception as e:
        print("pw=%s... ERR %s" % (pw[:4], str(e)[:60]))

if not hit:
    print("\n193 @8.200 not web-loginable - it may be in factory/onboarding limbo or wrong password.")
    print("(Beryl-side: agents=2 includes only Beryl-self + 195; 193 not yet adopted.)")
b.close()
print("\nDONE")



