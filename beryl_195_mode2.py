"""Confirm 195's real workMode (its lease + beacon status), then set 193 to that value
(via setBridgemodeinfo, likely BRIDGE). 195 = adopted reference. Fire with the CONFIRMED value."""
import os, sys, json, time, re
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

def fresh(host):
    for _ in range(3):
        n = Beacon2(host, "admin", P)
        try:
            if n.login():
                return n
        except Exception:
            pass
        time.sleep(3)
    return None

# 1) 195 lease - several sources
b = BerylSSH()
lease = ""
for cmd in ["cat /tmp/dhcp.leases 2>/dev/null | grep -i 'e0:1f:2b'",
            "cat /var/lib/misc/dnsmasq.leases 2>/dev/null | grep -i 'e0:1f:2b'",
            "logread -e 0 | grep -i 'e0:1f:2b' | grep -i 'DHCP' | tail -3"]:
    rc, out, _ = b.run(cmd, timeout=20)
    ips = re.findall(r"192\.168\.\d+\.\d+", out)
    if ips:
        lease = ips[0]
        print("195 lease via [%s]:" % cmd[:30], out.strip()[:160])
        break
# also from prplmesh conn_map (195 mac) - the device's own IP may be listed
rc, out, _ = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -B2 -A4 'MAC_24' | grep -oE '192\\.168\\.[0-9.]*' | head -1", timeout=30)
if out.strip():
    lease = out.strip()
b.close()
print("195 IP:", lease or "(unknown - will try common + scan)")

candidates = ([lease] if lease else []) + ["192.168.8.195", "192.168.8.142", "192.168.8.196", "192.168.8.140"]
ref_mode = None
for host in dict.fromkeys(candidates):
    n = fresh(host)
    if not n:
        print("  %s unreachable" % host); continue
    try:
        wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
        ms = n.get("mesh_status_web_app.cgi")
        serial = (ms.get("is_rgwSerialNo") or [{}])
        print("  195 %s : workMode=**%s** root=%s" % (host, wm, (ms.get("root_info") or [{}])[0].get("OnboardStatus")))
        if wm and wm != "RGW":   # adopted agent -> its mode value is the reference
            ref_mode = wm
        break
    except Exception as ex:
        print("  %s ERR %s" % (host, str(ex)[:40]))

print("\nreference agent-mode value:", ref_mode or "(fall back to BRIDGE)")
val = ref_mode or "BRIDGE"

# 2) set 193 to that value - JSON (writer is setBridgemodeinfo JSON POST) then form
n3 = fresh("192.168.18.1")
if not n3:
    print("193 unreachable"); sys.exit(0)
print("193 workMode before:", n3.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
flipped = False
for label, data, hdrs in [
    ("json %s=%s" % ("workMode", val), json.dumps({"workMode": val}), {"Content-Type":"application/json"}),
    ("json %s=%s" % ("beaconMode", val), json.dumps({"beaconMode": val}), {"Content-Type":"application/json"}),
    ("json %s=%s" % ("mode", val), json.dumps({"mode": val}), {"Content-Type":"application/json"}),
    ("json %s=%s" % ("bridgemode", val), json.dumps({"bridgemode": val}), {"Content-Type":"application/json"}),
    ("form %s=%s" % ("workMode", val), "csrf_token=%s&workMode=%s" % (n3.token, val), None),
    ("form %s=%s" % ("beaconMode", val), "csrf_token=%s&beaconMode=%s" % (n3.token, val), None),
]:
    m3 = fresh("192.168.18.1") or n3
    try:
        r = m3.s.post(m3.base + "/whw_beacon_mode_app_web_app.cgi", data=data, headers=hdrs, timeout=15)
        body = r.text.strip()[:150]
        ok = '"result":0' in body or '"result": 0' in body
        print("TRY %-22s -> %s : %s %s" % (label, r.status_code, body[:90], "<<< OK" if ok else ""))
        if ok:
            time.sleep(5)
            wm2 = fresh("192.168.18.1").get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
            print("   193 workMode now:", wm2)
            flipped = wm2 != "RGW"
            if flipped:
                print("\n>>> 193 FLIPPED to %s - now it will emit AP_AUTOCONFIGURATION_SEARCH" % wm2)
            break
    except Exception as ex:
        print("TRY %s ERR %s" % (label, str(ex)[:40]))
print("\nFLIPPED:", flipped)
print("DONE")


