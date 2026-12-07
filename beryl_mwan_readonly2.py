"""READ-ONLY batch 2: confirm both uplinks are live + kmwan is actually spreading.
No writes. Reuses BerylSSH."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd):
    rc, out, err = b.run(cmd, timeout=40)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, cmd.split(';')[0][:90]))
    print(out if out.strip() else "(empty)")

print("### A) ALL up interfaces + their IPs (which uplinks are live?)")
q("ip -4 -o addr show up 2>/dev/null; echo '--- link up ---'; ip -o link show up 2>/dev/null | grep -Ev 'lo|br-lan|br-guest|br-iot|@'")

print("\n### B) what is sta1 (the 10.239.12 wifi/phone uplink)? bridge/wifi/usb?")
q("brctl show 2>/dev/null; echo '--- sta1 parent ---'; readlink /sys/class/net/sta1 2>/dev/null; cat /sys/class/net/sta1/type 2>/dev/null; echo '--- wifi ifaces ---'; ubus call wifi status 2>/dev/null | head -40")

print("\n### C) is kmwan actually spreading? route to a public IP, repeated (does it alternate nexthops?)")
q("for i in 1 2 3 4 5 6; do ip route get 8.8.8.8 2>/dev/null | sed -n 's/.*src .*dev \\(eth0\\|sta1\\|wwan\\).*/\\1/p'; done")

print("\n### D) netifyd mode (per-connection balance vs failover) + health of each member")
q("cat /etc/init.d/netifyd 2>/dev/null | grep -i 'balance\\|mode\\|weight' | head; echo '--- netifyd log tail ---'; logread 2>/dev/null | grep -i 'netify\\|kmwan\\|wan' | tail -20")

print("\n### E) per-link measured speed (network-quality already collecting?) - recent speedtest results")
q("logread 2>/dev/null | grep -i 'speed\\|speedtest\\|mbps\\|kbps' | tail -15; echo '--- gl-dpi ---'; cat /tmp/*qos* 2>/dev/null | head; ubus call gl-network status 2>/dev/null | head -30")

print("\n### F) which physical uplink is the phone-mobile-plan (tethering)?")
q("ubus call gl_modem status 2>/dev/null | head -30; echo '--- usbnet/tether ---'; ls /sys/class/net/ | tr ' ' '\\n'; echo '--- wwan present? ---'; ls /sys/class/wwan 2>/dev/null || echo 'no wwan class'")

b.close()
print("\nDONE (read-only)")
