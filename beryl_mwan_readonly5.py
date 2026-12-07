"""READ-ONLY batch 5: prove independence of the two uplinks + per-leg internet.
No writes. Confirms: (1) does each leg independently reach the internet,
(2) is the Redmi/sta1 leg a genuinely separate pipe (mobile tethering subnet)
vs the same LAN as eth0, (3) exact default-route record layout for the diff."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd):
    rc, out, err = b.run(cmd, timeout=45)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, cmd[:95]))
    print(out if out.strip() else "(empty)")

print("### 1) per-leg internet, 4 packets each, two targets (proves each leg carries its own net)")
q("echo '== eth0 (wired ISP 116.87.x) =='; ping -I eth0 -c4 -W1 1.1.1.1 2>&1 | tail -2; ping -I eth0 -c2 -W1 8.8.8.8 2>&1 | tail -1; echo; echo '== sta1 (Redmi 10.239.12.x) =='; ping -I sta1 -c4 -W1 1.1.1.1 2>&1 | tail -2; ping -I sta1 -c2 -W1 8.8.8.8 2>&1 | tail -1")

print("\n### 2) independence: is sta1 a phone-tethering (mobile) subnet, distinct from the ISP?")
q("echo 'sta1 gateway:'; ip route show table main | grep 'dev sta1' | grep default; echo 'sta1 src:'; ip route show table main | grep 'dev sta1' | grep default; echo 'eth0 gateway:'; ip route show table main | grep 'dev eth0' | grep default; echo '--- is 10.239.12.x the Redmi tethering net? (gateway .58 = phone) ---'; ip neigh show 10.239.12.58 2>/dev/null; echo '--- sta1 signal/AP ---'; iw sta1 station dump 2>/dev/null | grep -iE 'SSID|signal avg|tx bitrate|rx bitrate' | head")

print("\n### 3) do the two legs see DIFFERENT public egress? (route a probe to two different externals per leg)")
q("echo -n 'eth0 -> 1.1.1.1 via: '; ip route get 1.1.1.1 from 116.87.201.156 2>/dev/null | grep -oE 'dev [a-z0-9]+' | head -1; echo -n 'sta1 -> 1.1.1.1 via: '; ip route get 1.1.1.1 from 10.239.12.43 2>/dev/null | grep -oE 'dev [a-z0-9]+' | head -1; echo '--- per-interface default gw (should be two DIFFERENT uplinks) ---'; ip route get default 2>/dev/null | head -6")

print("\n### 4) EXACT default-route records (numbered) for the fix diff")
q("ip route show table main 2>/dev/null | grep -nE '^default|nexthop'; echo '--- all tables with a default ---'; for t in $(ip route list table cache 2>/dev/null >/dev/null; echo main); do :; done; ip route list 2>/dev/null | grep -A3 '^default'")

print("\n### 5) is the mobile leg named anywhere for kmwan to track? (autoconfig output) + kmwan tmp conf")
q("ls -la /tmp/.kmwan* 2>/dev/null; echo '--- kmwan tmp conf ---'; cat /tmp/.kmwan.conf 2>/dev/null; echo '--- gl-network iface map (what GL.iNet calls wan/wwan/tethering) ---'; ubus call gl-network status 2>/dev/null | tr ',' '\n' | grep -iE 'interface|wan|wwan|tether|sta1|name' | head -30")

b.close()
print("\nDONE (read-only)")
