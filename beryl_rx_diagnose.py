"""Diagnose: why did i1905d log no RX this time?
[1] i1905d log: last RX lines (timestamps) + process start time
[2] i1905d alive interfaces (ubus)
[3] eth1 RX counters (did frames reach the NIC at all?)
[4] i1905d process state (pid, uptime)
"""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] last RX lines in i1905d.log (with context) ==")
print(bsh("grep -an 'RX' /var/log/i1905d.log 2>/dev/null | tail -8"))
print("-- log tail (any format) --")
print(bsh("tail -15 /var/log/i1905d.log 2>/dev/null"))

print("\n== [2] i1905d alive ifaces ==")
print(bsh("ubus call i1905d ifaces 2>&1 | head -40"))

print("\n== [3] eth1 counters ==")
print(bsh("cat /sys/class/net/eth1/statistics/rx_packets /sys/class/net/eth1/statistics/rx_bytes 2>/dev/null | head -2; echo; ip -s link show eth1 2>/dev/null | tail -4"))
print("-- multicast counters --")
print(bsh("cat /sys/class/net/eth1/statistics/multicast 2>/dev/null"))

print("\n== [4] i1905d process ==")
print(bsh("ps -A 2>/dev/null | grep -aiE 'i1905d|gl-mesh' | head -5"))
print("-- /proc/PID/stat start time --")
print(bsh("for p in $(pidof i1905d); do echo pid $p; awk '{print \"starttime_ticks=\"$22}' /proc/$p/stat; done; cat /proc/uptime | awk '{print \"uptime=\"$1}'"))

b.close()
print("\nDONE")
