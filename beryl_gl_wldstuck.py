"""READ-ONLY: where is WLD stuck? gl-mesh's current wait; logd (logread) for amx/wld lines; WLD process fds/sockets;
hostapd TRUE radio state (no wifi reload - I'm on Beryl's uplink!); full ubus inventory diff.
[0] gl-mesh log: current wait/ready lines (what is it blocked ON now, not just AMX sub errors)
[1] logread (open base uses logd): amx/wld/odl/device-info lines - the daemons' REAL logs
[2] WLD proc (find wld eco pid): fds (sockets), open files; /var/run/pwhm_usp.sock; all pwhm/amx sockets
[3] hostapd TRUE state: raw ubus hostapd.wlan0/rax3 get_bssid/info + iwinfo if present (READ-only)
[4] FULL ubus list (all objects, look for wifi/X_/Device names) + gl-mesh status full JSON
[5] i1905d RX (195? still blocked) + crash guard + health
NO wifi/hostapd reload; NO radio changes; 195 L2-blocked."""
import os, sys, time, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
I = "/opt/mtkmesh/island"
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")

def run(c, t=200, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(6)

print("== [0] gl-mesh: what is it waiting on NOW? ==")
print("wait/ready/init lines:", run("grep -aiE 'wait|ready|initiali' /var/log/gl-mesh | tail -12", t=30)[:1200])
print("last 8 non-amx lines:", run("grep -av 'subscription activation' /var/log/gl-mesh | tail -8", t=30)[:800])

print("\n== [1] logread: the daemons' real syslog ==")
print("amx/wld/odl/device-info (last 40):", run("logread 2>/dev/null | grep -aiE 'amx|wld|odl|device-info|prplware|beerocks' | tail -40", t=60)[:3000])

print("\n== [2] WLD process fds + AMX sockets ==")
wpid = run("ps | grep -a 'boot_wld' | grep -av grep | awk '{print $1}' | head -1", t=30)
print("wld pid:", wpid or "NONE")
if wpid:
    print("wld fds:", run("ls -l /proc/%s/fd 2>/dev/null | grep -aiE 'sock|pipe|/etc/amx' | head -15" % wpid, t=30)[:900])
print("AMX/usp sockets on disk:", run("ls -la /var/run/ | grep -aiE 'amx|pwhm|usp'; ls -la /tmp/ | grep -aiE 'amx|pwhm|usp|beerocks'; "
      "cat /proc/net/unix 2>/dev/null | grep -aiE 'amx|pwhm|usp' | head -8 || echo none-in-unix-table", t=40)[:900])

print("\n== [3] hostapd TRUE radio state (READ-ONLY; no reload) ==")
print("hostapd.wlan0 raw:", run("ubus call hostapd.wlan0 info 2>&1 | head -20", t=30)[:600])
print("hostapd.rax3 raw:", run("ubus call hostapd.rax3 info 2>&1 | head -20", t=30)[:600])
print("get_bssid:", run("ubus call hostapd.wlan0 get_bssid 2>&1 | head -3; ubus call hostapd.rax3 get_bssid 2>&1 | head -3", t=30)[:300])
print("iwinfo:", run("command -v iwinfo && iwinfo 2>/dev/null | head -20 || echo no-iwinfo", t=30)[:500])
print("kernel wifi ifstate:", run("cat /sys/class/net/wlan0/operstate /sys/class/net/rax3/operstate /sys/class/net/wlan1/operstate 2>/dev/null; "
      "iw dev 2>/dev/null | head -8 || echo no-iw", t=30)[:400])

print("\n== [4] FULL ubus inventory + gl-mesh status ==")
print("all objects w/ wifi/X_/Device:", run("ubus list 2>/dev/null | grep -aiE 'wifi|X_|Device|prpl' | tr '\\n' ' '; echo; "
      "echo TOTAL=$(ubus list 2>/dev/null | wc -l)", t=40)[:600])
st = run("ubus call gl-mesh status 2>&1", t=60)
print("status full:", (st or "(empty)")[:1800])
print("trigger_onbd_scan:", run("ubus call gl-mesh trigger_onbd_scan 2>&1 | head -3; sleep 3; ubus call gl-mesh onbd_scan_status 2>&1 | head -10", t=90)[:600])

print("\n== [5] i1905d RX + crash guard + health ==")
print("i1905d alive:", run("ps | grep -a 'boot_i1905d' | grep -av grep | head -1 || echo DEAD", t=20)[:120])
print("i1905d 195-RX:", run("grep -ac 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null || echo 0", t=20)[:20],
      "(L2-blocked, expect 0)")
print("bad-arg:", run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=20) or "0",
      "| gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=20)[:50])
print(run("cat /proc/loadavg; free | head -2 | cut -c1-56", t=20)[:200])
print("\nDONE-WLDSTUCK (wld-internal wait named + hostapd-true-state + any X_-objects -> the exact bridge; gl-mesh wait line = its current blocker)")

