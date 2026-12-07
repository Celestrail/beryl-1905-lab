"""READ-ONLY batch 3: PROVE kmwan is actually spreading + what sta1 is.
No writes."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd):
    rc, out, err = b.run(cmd, timeout=40)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, cmd[:90]))
    print(out if out.strip() else "(empty)")

print("### 1) does the default route ALTERNATE between eth0 and sta1? (the spread, observed not assumed)")
q("for i in $(seq 1 12); do ip -6 -4 route get 8.8.8.8 2>/dev/null | grep -oE 'dev (eth0|sta1)'; done | sort | uniq -c")

print("\n### 2) kernel multipath: the actual default route table entries (both nexthops present?)")
q("ip route show default; echo '--- fib entries ---'; ip route list table main | grep -E 'default|nexthop'")

print("\n### 3) what is sta1 joined to (the 10.239.12 AP)? = Beryl's own 2nd uplink identity")
q("iw dev 2>/dev/null; echo '--- station ---'; iw sta1 station dump 2>/dev/null | grep -E 'SSID|inet|signal|bss' | head; echo '--- route via sta1 gateway ---'; ip route show | grep sta1")

print("\n### 4) is a phone hotspot / tethering uplink actually present as a 3rd leg? (usbnet? tethering iface?)")
q("ls /sys/class/net/ | tr ' ' '\\n'; echo '--- any usb0/usb1/usbnet/wwan? ---'; ls /sys/class/net/ | grep -E 'usb|wwan|tether' || echo 'NONE: no phone/tether leg currently'; echo '--- kmwan member ifaces vs live ---'; for m in wan wwan tethering; do echo -n \"member $m -> \"; uci -q get kmwan.$m.interface; done")

print("\n### 5) netifyd balance mode actually enabled (is the userspace balancer on, not just installed?)")
q("ubus call gl-network status 2>/dev/null | grep -iE 'netify|balance|kbps|mbps' | head; echo '--- netifyd cmdline ---'; tr '\\0' ' ' </proc/7508/cmdline 2>/dev/null; echo; echo '--- recent balancer log ---'; logread -e 300 2>/dev/null | grep -iE 'netify|kmwan|balance|nexthop' | tail -15")

b.close()
print("\nDONE (read-only)")
