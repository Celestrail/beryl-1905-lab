"""READ-ONLY B-check: kmwan/netifyd live member state for the wwan (mobile) member."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=40):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

q("echo '## kmwan UCI member states'; uci show kmwan 2>/dev/null | grep -E 'wwan|global'; echo '## netifyd log'; logread -e 1500 2>/dev/null | grep -iE 'netify' | tail -15", "kmwan UCI + netifyd log")
q("echo '## try ubus methods on hotplug.kmwan'; for m in list get_state state members status get_status show; do echo \"-- $m:\"; timeout 5 ubus call hotplug.kmwan $m 2>&1 | head -6; done", "ubus kmwan method discovery", 60)
q("echo '## state files'; ls -la /tmp/ 2>/dev/null | grep -iE 'kmwan|netif' ; ls /var/lib/ 2>/dev/null | grep -iE 'kmwan|netif'; cat /tmp/netifyd.state 2>/dev/null | head -20; echo '## netifyd help'; timeout 5 /usr/sbin/netifyd -h 2>&1 | head -30", "netifyd state files + help")
q("echo '## conntrack flow sample: is sta1 currently carrying an active download?'; timeout 8 cat /sys/class/net/sta1/statistics/rx_bytes; sleep 3; cat /sys/class/net/sta1/statistics/rx_bytes", "sta1 idle rx check")

b.close()
print("\nDONE (read-only B check)")
