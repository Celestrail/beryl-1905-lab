"""READ-ONLY: what does GL.iNet's multi-WAN already do on Beryl?
Reuses the other session's BerylSSH (beryl_ssh.py). No writes, no config edits,
no mesh/firmware commands. Just inspects kmwan/netifyd + live uplink state.
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def q(cmd):
    rc, out, err = b.run(cmd, timeout=40)
    tag = "OK" if rc == 0 else "rc=%s" % rc
    print("\n=== [%s] %s ===" % (tag, cmd.split(';')[0][:90]))
    print(out if out.strip() else "(empty)")
    if err.strip():
        print("err:", err[:300])

print("### 1) installed balancer packages (which multi-WAN stack is present)")
q("opkg list-installed 2>/dev/null | grep -Ei 'kmwan|netify|mwan3|balance|multipath' ; ls /usr/bin/ /usr/sbin/ 2>/dev/null | grep -Ei 'kmwan|netify|mwan' | sort -u")

print("\n### 2) live kmwan config (UCI, as it is NOW - not the 12-06 backup)")
q("uci show kmwan 2>/dev/null")

print("\n### 3) live netifyd config")
q("uci show netifyd 2>/dev/null; echo '--- netifyd-opkg ---'; uci show netifyd-opkg 2>/dev/null | head -40")

print("\n### 4) kmwan running state (does it balance, which members are up)")
q("cat /tmp/.kmwan.conf 2>/dev/null | head -40; echo '--- kmwan status api ---'; ubus call gl-kmwan status 2>/dev/null | head -60; echo '--- ps ---'; ps | grep -Ei 'kmwan|netifyd' | grep -v grep")

print("\n### 5) actual uplink interfaces + which carry real IP (live)")
q("ip -4 -o addr show up 2>/dev/null | grep -E 'eth|wwan|tether|modem|usb' ; echo '--- default routes (who is the default WAN) ---'; ip route show default")

print("\n### 6) cellular / tethering members live?")
q("uci show cellular 2>/dev/null | head -40; echo '--- wwan state ---'; ubus call mobilemodem status 2>/dev/null | head -40; cat /sys/class/wwan/wwan0/type 2>/dev/null")

print("\n### 7) any GL.iNet 'Internet Balancer' / 'Smart QoS' / measured-speed feature enabled?")
q("uci show gl_dpi_qos 2>/dev/null | head -30; echo '--- network-quality ---'; uci show network-quality 2>/dev/null | head -30; echo '--- route_policy ---'; uci show route_policy 2>/dev/null | head -30")

b.close()
print("\nDONE (read-only)")
