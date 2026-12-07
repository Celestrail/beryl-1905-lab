"""Diagnose 193 @ 8.200 login failure precisely:
[1] PC -> 8.200: raw TCP 443 connect? TLS handshake? HTTP status? (distinguish
    'no web' vs 'web up but bad creds')
[2] Beryl -> 8.200: same, different source (rules out ICS/PC path issues)
[3] more password candidates (sticker P already stale? factory defaults?)
[4] lease age: when was 8.200 handed out (recent = 193 alive & active)"""
import os, sys, json, time, socket, ssl, datetime
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

IP = "192.168.8.200"

def probe(host, label):
    print("-- %s: TCP 443 connect to %s --" % (label, host))
    try:
        s = socket.create_connection((host, 443), timeout=8)
        print("  TCP connect: OK")
        ctx = ssl.create_default_context()
        ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
        try:
            w = ctx.wrap_socket(s, server_hostname=host)
            print("  TLS handshake: OK (%s)" % w.version())
            w.close()
        except Exception as e:
            print("  TLS: %s" % str(e)[:80])
            s.close()
    except Exception as e:
        print("  TCP connect FAIL: %s" % str(e)[:80])
        return False
    # raw HTTPS GET with urllib
    try:
        import urllib.request
        req = urllib.request.Request("https://%s/login_app.cgi?chk" % host)
        hdl = urllib.request.HTTPSHandler(context=ssl.create_default_context(
            check_hostname=False))
        r = urllib.request.urlopen(req, timeout=10, context=ssl._create_unverified_context())
        print("  HTTPS /login_app.cgi?chk -> %d %s" % (r.status, r.read()[:200].decode('utf-8','replace')))
    except Exception as e:
        print("  HTTPS GET: %s" % str(e)[:120])
    return True

print("== [1] PC -> 8.200 ==")
ok_pc = probe(IP, "PC")

print("\n== [2] Beryl -> 8.200 ==")
b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]
print("  tcp check:", bsh("timeout 6 bash -c 'echo | timeout 5 nc 192.168.8.200 443 && echo OPEN || echo CLOSED' 2>/dev/null || echo '(nc missing, trying curl)'"))
print(bsh("timeout 12 curl -sk -o /dev/null -w 'http_code=%%{http_code} ssl_verify=%%{ssl_verify_result}\\n' https://192.168.8.200/login_app.cgi?chk 2>&1 | head -3"))
print(bsh("timeout 12 curl -sk https://192.168.8.200/login_app.cgi?chk 2>&1 | head -c 400"))

print("\n== [3] password candidates @ 8.200 (PC) ==")
from nokia_beacon2 import Beacon2
for pw in ("__NOKIA_UI_PASS__", "__PSK_CANDIDATE__", "admin", "admin123", "nokia", "password"):
    try:
        n = Beacon2(IP, "admin", pw)
        for _ in range(2):
            try:
                if n.login():
                    j = n.get("login_app.cgi?chk") or {}
                    print("  pw=%s -> LOGIN OK serial=%s onboard=%s" % (pw, j.get("gwsnum"), j.get("onboard")))
                    break
            except Exception:
                time.sleep(1.5)
    except Exception as e:
        print("  pw=%s ERR %s" % (pw, str(e)[:50]))

print("\n== [4] lease freshness ==")
print("now:", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
print(bsh("cat /tmp/dhcp.leases 2>/dev/null | grep -aiE 'ac:8f:a9|8.200' | head -3"))
print("-- 8.200 ICMP from Beryl --")
print(bsh("ping -c2 -W1 192.168.8.200 2>/dev/null | grep -a 'bytes from' | head -2") or "still no ICMP reply")
b.close()
print("\nDONE")


