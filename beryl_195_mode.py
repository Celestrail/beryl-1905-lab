"""Read 195's actual workMode + 193's FULL beacon-mode enum (valid values), then
fire setBridgemodeinfo on 193 with the CORRECT value (likely BRIDGE/AP_BRIDGE, not AP).
195 = the proven-adopted reference; its workMode value is what the writer wants."""
import os, sys, json, time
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

# 1) find 195's lease IP on Beryl, then read its workMode
b = BerylSSH()
rc, out, _ = b.run("cat /var/lib/misc/dnsmasq.leases 2>/dev/null | grep -i 'e0:1f:2b' || logread -e 0 | grep -i 'e0:1f:2b' | grep -i dhcp | tail -2", timeout=20)
print("==== 195 lease ====")
print(out.strip() or "(not in leases)")
m = re = __import__("re")
ips = m.findall(r"192\.168\.\d+\.\d+", out)
print("195 candidate IPs:", ips[:4])
b.close()

# 2) 195 workMode (try its lease + last known)
for host in ips[:4] + ["192.168.8.142", "192.168.8.195"]:
    n = fresh(host)
    if not n:
        print("195 %s unreachable" % host); continue
    try:
        wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
        print("195 workMode (%s): **%s**" % (host, wm))
        # also pull its full beacon_mode status for the value enum
        for _ in range(4):
            mm = fresh(host)
            try:
                full = mm.get("whw_beacon_mode_app_status_web_app.cgi")
                print("195 full beacon_mode status:", json.dumps(full)[:400])
                break
            except Exception:
                time.sleep(3)
        break
    except Exception as ex:
        print("195 %s ERR %s" % (host, str(ex)[:50]))

# 3) 193 full beacon-mode enum (the source of valid mode values) - retry, defensive
n3 = fresh("192.168.18.1")
print("\n==== 193 FULL beacon_mode status (mode enum) ====")
got = False
for _ in range(6):
    mm = fresh("192.168.18.1")
    if not mm:
        time.sleep(3); continue
    try:
        full = mm.get("whw_beacon_mode_app_status_web_app.cgi")
        print(json.dumps(full, indent=1)[:1500])
        got = True
        break
    except Exception:
        time.sleep(4)
if not got:
    print("193 full status unreachable - valid values not directly readable; will infer from 195")
print("DONE")

