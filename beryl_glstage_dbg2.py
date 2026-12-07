"""Make GL daemons' errors visible + fix /etc/amx tree, then re-test stages.
[1] copy island etc/amx tree -> /etc/amx (device-info/wld/cli odls were missing)
[2] start syslog capture: busybox syslogd -> /tmp/syslog (create /dev/log) so eco.log lines land somewhere
[3] i1905d foreground 20s -> capture stdout + syslog + dmesg + /var/log/gl-mesh-bt
[4] gl-mesh foreground 25s -> same
[5] ubusd running? /proc/gl-hw-info present? (devinfo inputs)
[6] health. Beryl stays calm (foreground only, no respawn loops)."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def run(c, t=120, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

I = "/opt/mtkmesh/island"
print("== [1] /etc/amx tree: merge island's ==")
print(run(("ls /etc/amx/ 2>/dev/null | tr '\\n' ' '; echo; "
          "for d in $(ls %s/etc/amx/ 2>/dev/null); do mkdir -p /etc/amx/$d; cp -rn %s/etc/amx/$d/. /etc/amx/$d/ 2>/dev/null; done; "
          "echo now:; ls /etc/amx/ | tr '\\n' ' '; echo; ls /etc/amx/device-info/ 2>/dev/null; ls /etc/amx/wld/ 2>/dev/null | head -3") % (I, I), t=60)[:600])

print("\n== [2] syslog capture up ==")
print("logd?:", run("ls -la /sbin/logd /usr/sbin/logd 2>/dev/null; ps | grep -a logd | grep -av grep | head -2")[:300] or "(no logd)")
print("syslogd up:", run("ps | grep -a syslogd | grep -av grep | head -2")[:200] or "(none)")
# busybox syslogd with -O logfile + -L? check applet flags first, then start if possible
print("syslogd flags:", run("busybox syslogd --help 2>&1 | head -6")[:400])
print("start:", run("( busybox syslogd -O /tmp/syslog -m 0 & ) ; sleep 1; ps | grep -a syslogd | grep -av grep | head -2; "
      "ls -la /dev/log 2>/dev/null || echo no-dev-log; echo testline | busybox logger 2>&1; sleep 1; tail -3 /tmp/syslog 2>/dev/null || echo syslog-empty")[:600])

print("\n== [3] i1905d foreground 20s ==")
run("pkill -f 'mtkmesh/island/usr/sbin' 2>/dev/null; sleep 2", t=30)
print("stdout:", run("timeout 20 /opt/mtkmesh/run-i1905d.sh > /tmp/i1905d-fg.log 2>&1; echo rc=$?; cat /tmp/i1905d-fg.log | head -30", t=60)[:1200] or "(no stdout)")
print("alive?:", run("ps | grep -a 'i1905d' | grep -av grep | head -3")[:300] or "(dead)")
print("syslog lines:", run("grep -aiE 'i1905d|eco|gl-mesh' /tmp/syslog 2>/dev/null | tail -25")[:1000] or "(no syslog lines)")
print("bt file:", run("cat /var/log/gl-mesh-bt 2>/dev/null | tail -10; ls -la /var/log/gl-mesh-bt 2>/dev/null")[:500] or "(no bt)")
print("dmesg:", run("dmesg 2>/dev/null | tail -8")[:400] or "(dmesg locked)")

print("\n== [4] gl-mesh foreground 25s ==")
print("stdout:", run("timeout 25 /opt/mtkmesh/run-glmesh.sh > /tmp/glmesh-fg.log 2>&1; echo rc=$?; cat /tmp/glmesh-fg.log | head -30", t=70)[:1200] or "(no stdout)")
print("alive?:", run("ps | grep -a 'gl-mesh' | grep -av grep | head -3")[:300] or "(dead)")
print("syslog:", run("grep -aiE 'gl-mesh|eco' /tmp/syslog 2>/dev/null | tail -30")[:1200] or "(none)")

print("\n== [5] inputs present? ==")
print("ubusd:", run("ps | grep -a ubusd | grep -av grep | head -2")[:200] or "(NOT running!)")
print("/proc/gl-hw-info:", run("cat /proc/gl-hw-info/model 2>/dev/null; cat /proc/gl-hw-info/device_mac 2>/dev/null; ls /proc/gl-hw-info/ 2>/dev/null | head -5")[:300] or "(absent!)")
print("/proc/gl-hw:", run("ls /proc/ | grep -ai gl")[:200] or "(no gl proc)")

print("\n== [6] health ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-DBG2 (the per-stage error now visible -> supply exactly that)")
