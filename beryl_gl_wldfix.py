"""WLD ODL gap fix: copy island etc/amx ODL tree -> /etc/amx (create-if-missing), restart devinfo+wld,
verify X_PRPLWARE AMX objects + gl-mesh subscription resolution.
[0] inventory: island etc/amx vs /etc/amx (what's missing); amxrt NEEDED libs resolve w/ island LD?
[1] copy missing ODLs (create-if-missing only)
[2] kill devinfo/wld only; restart devinfo (10s) then wld (25s); per-stage log tails
[3] VERIFY: ubus objects X_PRPLWARE-COM_* present? wld alive? gl-mesh 'subscription activation failed' STOPPED?
[4] gl-mesh status: initialized? get_topology? onbd_code?
[5] crash guard + health
TRIM-LEDGER += /etc/amx/** ODL files (island originals, create-if-missing)"""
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
            time.sleep(8)

LDL = "export LD_LIBRARY_PATH=%s/lib:%s/usr/lib:%s/usr/local/lib:/usr/lib" % (I, I, I)

print("== [0] ODL inventory + amxrt lib resolution ==")
print("island etc/amx files:", run("find %s/etc/amx -type f 2>/dev/null | head -40" % I, t=40)[:1200])
print("beryl /etc/amx files:", run("find /etc/amx -type f 2>/dev/null | head -40")[:600] or "(empty dirs)")
print("amxrt NEEDED check:", run("%s ldd %s/usr/bin/amxrt 2>&1 | grep -aE 'not found|libamx|libevent|libyajl|liburiparser|libcap' | head -12" % (LDL, I), t=40)[:600] or "(all resolved)")

print("\n== [1] copy missing ODLs (create-if-missing) ==")
print(run("for d in $(ls %s/etc/amx/ 2>/dev/null); do mkdir -p /etc/amx/$d; "
          "for f in $(find %s/etc/amx/$d -type f 2>/dev/null); do rel=${f#%s/etc/amx/}; "
          "[ -e /etc/amx/$rel ] || { cp -a $f /etc/amx/$rel && echo COPIED $rel; }; done; done; "
          "echo --result--; find /etc/amx -type f | head -30; ls /etc/amx/device-info/ /etc/amx/wld/ 2>/dev/null | head -15" % (I, I, I), t=60)[:1600])

print("\n== [2] restart devinfo + wld (kill only these two stages) ==")
print(run("for p in $(ps | grep -aE 'run-devinfo|run-wld' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done; sleep 2; "
          "setsid sh /opt/mtkmesh/run-devinfo.sh >/var/log/gl-devinfo.log 2>&1 </dev/null & sleep 12; "
          "echo --devinfo--; ps | grep -a 'run-devinfo\\|device-info' | grep -av grep | head -2 || echo DEAD; "
          "tail -8 /var/log/gl-devinfo.log", t=90)[:900])
print(run("setsid sh /opt/mtkmesh/run-wld.sh >/var/log/gl-wld.log 2>&1 </dev/null & sleep 25; "
          "echo --wld--; ps | grep -aE 'run-wld|wld' | grep -av grep | head -3 || echo DEAD; "
          "tail -15 /var/log/gl-wld.log", t=120)[:1400])

print("\n== [3] VERIFY AMX objects + gl-mesh subscription ==")
print("ubus X_PRPLWARE objects:", run("ubus list 2>/dev/null | grep -aiE 'prplware|X_PRPL' | head -15 || echo NONE", t=40)[:500])
print("amx-cli status:", run("%s %s/usr/bin/amx-cli -s status 2>&1 | head -20" % (LDL, I), t=60)[:1000] or "(amx-cli silent/fail)")
sub300 = int((run("tail -300 /var/log/gl-mesh | grep -ac 'subscription activation failed'", t=30) or "0"))
print("wifi-ctrl errors in last 300 gl-mesh lines:", sub300)
print("gl-mesh tail:", run("tail -12 /var/log/gl-mesh", t=30)[:900])

print("\n== [4] gl-mesh init state ==")
st = run("ubus call gl-mesh status 2>&1 | head -50", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
cod = re.search(r'"code"\s*:\s*"(\d+)"', st or "")
print("initialized:", ini.group(1) if ini else "?", "| onbd code:", cod.group(1) if cod else "(none)")
print("get_topology:", run("ubus call gl-mesh get_topology 2>&1 | head -30", t=60)[:900])
print("onbd_scan:", run("ubus call gl-mesh trigger_onbd_scan 2>&1 | head -3; ubus call gl-mesh onbd_scan_status 2>&1 | head -8", t=90)[:500])

print("\n== [5] crash guard + health ==")
now = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0"))
print("bad-arg:", now, "(baseline 0 this session; 195 L2-blocked)")
print("gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=30)[:80])
print("eco/amxrt procs:", run("ps | grep -aE 'eco|amxrt' | grep -av grep | wc -l", t=30)[:40])
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:220])
print("\nDONE-WLDFIX (X_PRPLWARE objects + subs stopped + initialized:true = join window: unblock 195 w/ guard + PBC/onbd_scan)")

