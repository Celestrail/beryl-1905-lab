"""Find 195's OOB cable-side IP on 8.x (Beryl-side sweep), else prepare phone-join route.
[1] full 8.x ping sweep from Beryl (30s) -> ip neigh for e0:1f:2b
[2] check dhcp.leases mtime/content for a NEW e0:1f:2b lease
[3] if found: probe its web (chk/onboard/workMode) from Beryl via curl
[4] if not found: print phone-join plan (NOKIA-B381 + sticker P)"""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=90):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]

print("== [0] lease table mtime + full e0:1f:2b entries ==")
print(bsh("stat -c '%y' /tmp/dhcp.leases; cat /tmp/dhcp.leases | grep -aiE 'e0:1f:2b' "))

print("\n== [1] 8.x sweep from Beryl (~30s) ==")
sw = bsh("for i in $(seq 2 254); do ping -c1 -W1 192.168.8.$i >/dev/null 2>&1 & done; wait; "
         "echo '--- neigh ---'; ip neigh | grep -ai 'e0:1f:2b'; "
         "echo '--- any host e0:1f:2b arp ---'; grep -ai 'e0:1f:2b' /proc/net/arp", t=120)
print(sw[:1200])

print("\n== [2] re-check leases after sweep ==")
print(bsh("cat /tmp/dhcp.leases | grep -aiE 'e0:1f:2b'"))

# [3] probe candidate IPs found (or known OOB guesses) from Beryl
cands = ["192.168.8.195", "192.168.8.199", "192.168.1.1"]
for ip in cands:
    r = bsh("ping -c1 -W1 %s 2>/dev/null | grep -ac 'bytes from'" % ip, t=10)
    if r and r != "0":
        print("\n== [3] %s alive - probe OOB web ==" % ip)
        print(bsh("timeout 8 curl -sk 'https://%s/login_app.cgi?chk' 2>/dev/null | head -c 400; echo" % ip, t=20))
        print(bsh("timeout 8 curl -sk 'https://%s/whw_beacon_mode_app_status_web_app.cgi?getWorkMode' 2>/dev/null | head -c 300; echo" % ip, t=20))

print("\n== [4] phone-join route (if OOB admin only on NOKIA-B381 WiFi) ==")
print("SSID=NOKIA-B381 PSK-candidate: sticker P (__PSK_CANDIDATE__) / OOB default; phone 192.168.8.181:5555 "
      "(rooted, adb) can join via WifiConfigStore.xml edit; OOB gateway likely 192.168.1.1")
print("phone current wifi:", bsh("echo '(checked from phone side in next step)'"))
b.close()
print("\nDONE")

