"""Re-fire AP_Bridge trigger on 193 (now cabled behind 195), then watch Beryl side for adoption.
Trigger (UI-verified): POST whw_beacon_mode_app_web_app.cgi  csrf_token + act=setWorkMode&brEnable=1
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")

n = Beacon2("192.168.18.1", "admin", PASS)
print("login 18.1:", "OK" if n.login() else "FAIL")
if not n.sid:
    sys.exit(1)
try:
    print("workMode pre:", n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
except Exception as ex:
    print("workMode pre ERR:", str(ex)[:60])

r = n.s.post("https://192.168.18.1/whw_beacon_mode_app_web_app.cgi",
             data="csrf_token=%s&act=setWorkMode&brEnable=1" % n.token, timeout=30)
print("trigger resp:", r.status_code, r.text[:150])

print("waiting 60s for 193 to apply + pull DHCP through 195...")
time.sleep(60)

# back via 18.1 or 8.193
for host in ["192.168.18.1", "192.168.8.193"]:
    try:
        n2 = Beacon2(host, "admin", PASS)
        if n2.login():
            print("193@%s workMode:" % host, n2.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
            break
    except Exception:
        pass

print("\n--- Beryl side ---")
b = BerylSSH()
rc, out, err = b.run("ip -o -4 neigh | grep -iE 'MAC_17'", timeout=15)
print("193 v4 on br-lan:", out.strip() or "(none)")
rc, out, err = b.run("logread | grep 'dnsmasq-dhcp' | grep -i 'ac:8f:a9' | tail -4", timeout=15)
print("193 dhcp:", out.strip() or "(none)")
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | awk '/ac:8f:a9/{f=1} f&&/RADIO/{print; c++} f&&/Device\\[/&&!/ac:8f:a9/{exit} END{if(!c)print \"(bare - no radios)\"}'", timeout=25)
print("193 radios on Beryl:", out.strip() or "(none)")
b.close()
print("DONE")


