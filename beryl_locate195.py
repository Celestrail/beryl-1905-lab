"""One-shot: locate 195 (its UI is up), check Beryl saw its frames, read 195's root state."""
import os, sys, socket, time, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

# 1) locate 195: sweep 443 on 8.x + 18.x + candidate homes
def t(ip, p):
    try:
        s = socket.socket(); s.settimeout(1.0); s.connect((ip, p)); s.close(); return True
    except Exception:
        return False

found = []
for ip in ("192.168.8.195", "192.168.18.195", "192.168.8.1", "192.168.8.193",
           "192.168.18.193", "192.168.18.1", "192.168.8.197", "192.168.8.207",
           "192.168.8.222", "192.168.8.231", "192.168.8.232", "192.168.8.233"):
    if t(ip, 443):
        found.append(ip)
print("443-open hosts:", found)

# 2) did Beryl see any i1905d frames FROM 195 (RX) since its power-on?
b = BerylSSH()
rc, out, _ = b.run(
    "grep -a 'MAC_24\\|e01f2bd1b381' /var/log/i1905d.log 2>/dev/null | tail -10; "
    "echo ---RX-summary---; grep -ac RX /var/log/i1905d.log", timeout=30)
print("=== Beryl i1905d: any 195 (e01f...) frames? ===")
print(out.strip() or "(none)")
b.close()

# 3) read 195's own state from whichever home it landed on
pw = "__PSK_CANDIDATE__"
for ip in found:
    if ip in ("192.168.8.1",):   # Beryl itself
        continue
    n = Beacon2(ip, "admin", pw)
    try:
        if n.login():
            print("\n=== 195 GUI at", ip, "=== login OK")
            for path in ("whw_gatewayrdy_status_app.cgi", "whw_beacon_mode_app.cgi?getWorkMode",
                         "whw_zerotouchonb_status_app.cgi?gmode=get", "wlan_list_app.cgi"):
                try:
                    d = n.get(path)
                    print("%-40s -> %s" % (path, json.dumps(d)[:300]))
                except Exception as e:
                    print("%-40s ERR %s" % (path, str(e)[:80]))
            break
        else:
            print("login fail at", ip)
    except Exception as e:
        print("connect err", ip, str(e)[:100])


