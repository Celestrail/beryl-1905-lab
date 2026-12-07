"""195 FIX step 1 (read-only): find where 195's admin is now + its out-of-box SSID.
[1] probe 195 web on br-lan candidates (8.195, 8.199)
[2] Beryl radio scan: 195's BSS (BSSID e0:1f:2b:d1:b3:*) -> out-of-box SSID
[3] i1905d current log: what Beryl REPLIED after 195's 21:51 SEARCH (0x0008/WSC?)
[4] is new_join_confirmed still set on gl-mesh?"""
import os, sys, json, time, ssl, urllib.request
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def try_web(ip, label):
    print("-- %s: %s --" % (label, ip))
    try:
        s = socket.create_connection((ip, 443), timeout=6)
        print("  TCP443 OK")
        s.close()
    except Exception as e:
        print("  TCP443: %s" % str(e)[:60])
        return False
    try:
        r = urllib.request.urlopen(
            "https://%s/login_app.cgi?chk" % ip, timeout=10,
            context=ssl._create_unverified_context())
        print("  ?chk ->", r.status, r.read()[:250].decode("utf-8", "replace"))
        return True
    except Exception as e:
        print("  ?chk ->", str(e)[:120])
        return False

import socket
print("== [1] 195 web candidates ==")
up195 = try_web("192.168.8.195", "root lease")
up199 = try_web("192.168.8.199", "fronthaul lease")

b = BerylSSH()
def bsh(cmd, t=40):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]

print("\n== [2] Beryl radio scan: 195's out-of-box BSS ==")
out = bsh("iw dev rax0 scan 2>/dev/null | grep -aB2 -A6 'e0:1f:2b:d1:b3' | head -40; "
          "iw dev ra0 scan 2>/dev/null | grep -aB2 -A6 'e0:1f:2b:d1:b3' | head -40", t=60)
print(out if out else "(no 195 BSS on rax0/ra0)")

print("\n== [3] i1905d: Beryl's REPLY after 195's SEARCH (current + rotated logs) ==")
print(bsh("grep -a -E 'TX src: MAC_09.*(0x0008|0x0009|AP_AUTOCONFIGURATION)' /var/log/i1905d.log /tmp/log/i1905d.* 2>/dev/null | tail -10"))
print("-- i1905d current log: last lines --")
print(bsh("tail -6 /var/log/i1905d.log 2>/dev/null"))

print("\n== [4] gl-mesh onboarding flags still armed? ==")
print(bsh("grep -aE 'new_join_confirmed|onboard' /etc/config/gl-mesh 2>/dev/null"))
print("-- gl-mesh status (onbd_code / wps / node_add) --")
print(bsh("ubus call gl-mesh status 2>/dev/null | head -c 500"))

b.close()
print("\nDONE")

