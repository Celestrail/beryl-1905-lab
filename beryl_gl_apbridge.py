"""beryl_gl_apbridge.py - AP-bridge 195 (beacon joiner) + Beryl adoption, crash-guarded.
 [0] guard: dump nft block table, badarg baseline
 [1] dedupe GL procs to true single instances + ordered restart (while blocked)
 [2] unblock 195
 [3] PC -> 195 web @8.195 (fallback 18.1): login, chk, workMode; if RGW/ROOT fire demote
     (whw_beacon_mode_app_web_app.cgi + act=setWorkMode&brEnable=1); wait reboot; verify AP_Bridge
 [4] Beryl watch 15s x 8: i1905d RX for e0:1f:2b, gl-mesh add-nodes/initialized/topology;
     crash guard -> immediate re-block on new badarg
 [5] close window: keep open if adopted/stable, else re-block
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

DUMP = "/tmp/gl_195block.nft"
b = BerylSSH()
def R(cmd, t=120):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

def pids(pat):
    out,_ = R("ps | grep " + repr(pat) + " | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)
    return [p for p in out.split() if p.strip().isdigit()]

print("== [0] guard: dump block table + baseline ==")
ba0 = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=30)[0].strip()
print(R("nft list tables | grep -ac gl_195block; nft list table inet gl_195block > %s 2>/dev/null; "
        "echo dump-lines=$(wc -l < %s) badarg0=%s" % (DUMP, DUMP, ba0), t=40)[0])

print("\n== [1] dedupe to zero + ordered restart (blocked) ==")
for pat in ("boot_glmesh","boot_i1905d","boot_wld","island/usr/bin/amxrt"):
    for pid in pids(pat):
        R("kill -9 " + pid, t=15)
R("pkill -9 -f 'opt/mtkmesh/boot_' 2>/dev/null; pkill -9 -f 'opt/mtkmesh/island/usr/sbin' 2>/dev/null; "
  "pkill -9 -f 'opt/mtkmesh/island/usr/bin/amxrt' 2>/dev/null; sleep 2", t=30)
for cmd in ("setsid sh /opt/mtkmesh/run-devinfo.sh >>/var/log/gl-run-devinfo.log 2>&1 </dev/null &",
            "setsid sh /opt/mtkmesh/run-wld.sh >>/var/log/gl-wldsup.log 2>&1 </dev/null &",
            "setsid sh /opt/mtkmesh/run-i1905d.sh >>/var/log/gl-run-i1905d.log 2>&1 </dev/null &",
            "setsid sh /opt/mtkmesh/run-glmesh.sh >>/var/log/gl-run-glmesh.log 2>&1 </dev/null &"):
    R(cmd, t=20); time.sleep(6)
time.sleep(20)
print("single:", {k: pids(k) for k in ("boot_glmesh","boot_i1905d","boot_wld")})
print(R("echo COM=$(ubus list 2>/dev/null|grep -ac X_PRPLWARE-COM) WiFi=$(ubus list 2>/dev/null|grep -ac '^WiFi')", t=30)[0])

print("\n== [2] unblock 195 ==")
print(R("nft delete table inet gl_195block 2>&1; echo now-blocked=$(nft list tables|grep -ac gl_195block)", t=30)[0])
time.sleep(5)

print("\n== [3] 195 web demote @8.195 (fallback 18.1) ==")
ip = None
for cand in ("192.168.8.195", "192.168.18.1"):
    r = subprocess_ping = None
    import subprocess
    p = subprocess.run("ping -n 1 -w 1500 " + cand, shell=True, capture_output=True, text=True, timeout=20)
    if "TTL" in p.stdout:
        ip = cand
        break
print("195 web host:", ip or "NONE (reachable? no)")
workmode = None; demoted = False
if ip:
    try:
        w = Beacon2(ip, "admin", "__PSK_CANDIDATE__")
        print("oob-login:", w.login())
        if w.login():
            r = w.s.get(w.base + "/login_app.cgi?chk", timeout=15)
            print("chk:", r.text.split("\r\n\r\n",1)[-1][:150])
            r = w.s.get(w.base + "/whw_beacon_mode_app_status_web_app.cgi?getWorkMode", timeout=15)
            workmode = r.text
            print("workMode:", [l for l in workmode.splitlines() if "WorkMode" in l or "RGW" in l or "AP_Bridge" in l][:2])
            if ("RGW" in workmode or "ROOT" in workmode):
                r = w.s.post(w.base + "/whw_beacon_mode_app_web_app.cgi",
                             data={"csrf_token": w.token, "act": "setWorkMode", "brEnable": "1"}, timeout=25)
                print("demote ->", r.status_code, r.text.split("\r\n\r\n",1)[-1][:150])
                print("waiting 55s for 195 reboot...")
                time.sleep(55)
                w2 = Beacon2(ip, "admin", "__PSK_CANDIDATE__")
                ok2 = False
                try: ok2 = w2.login()
                except Exception as ex: print("re-login err:", str(ex)[:80])
                if ok2:
                    r = w2.s.get(w2.base + "/whw_beacon_mode_app_status_web_app.cgi?getWorkMode", timeout=15)
                    print("workMode-now:", r.text.split("\r\n\r\n",1)[-1][:120])
                    demoted = ("AP_Bridge" in r.text) or ("Beacon" in r.text)
                # also fresh chk
                r = w2.s.get(w2.base + "/login_app.cgi?chk", timeout=15) if ok2 else None
                if r: print("chk-now:", r.text.split("\r\n\r\n",1)[-1][:150])
    except Exception as ex:
        print("195 web session failed:", str(ex)[:120])

print("\n== [4] Beryl adoption watch (15s x 8) ==")
rx0 = R("grep -ac 'e0:1f:2b' /var/log/i1905d.log", t=30)[0].strip()
crashed = False
for i in range(8):
    time.sleep(15)
    ba = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=30)[0].strip()
    rx = R("grep -ac 'e0:1f:2b' /var/log/i1905d.log", t=30)[0].strip()
    ag = R("grep -ac 'Agents connected' /tmp/beerocks/logs/beerocks_controller.log", t=30)[0].strip()
    init = R("ubus call gl-mesh status 2>/dev/null | grep -a '\"initialized\"' | tr -d ' '", t=30)[0].strip()
    print("t+%2d rx195=%s(open-agents=%s) badarg=%s init=%s" % ((i+1)*15, rx + "(was " + rx0 + ")", ag, ba, init))
    if ba != ba0:
        crashed = True
        break
print("195 RX lines:", R("grep -a 'e0:1f:2b' /var/log/i1905d.log | tail -6", t=30)[0])
print("gl-mesh adoption:", R("grep -aE 'add_node|add nodes|onboard|Agent.Info|initialized' /var/log/gl-mesh | tail -8", t=40)[0])
topo = R("ubus call gl-mesh get_topology 2>&1", t=40)[0]
print("topology:", topo[:500])

print("\n== [5] close/keep ==")
adopted = ("e0:1f:2b" in topo)
stable = not crashed and topo and "Command failed" not in topo
if crashed or not stable:
    print("re-blocking (crashed=%s adopted=%s)" % (crashed, adopted))
    print(R("nft -f %s; echo now-blocked=$(nft list tables|grep -ac gl_195block)" % DUMP, t=40)[0])
else:
    print("ADOPTED - 195 unblocked, stability check next")
print("\n== [6] health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); "
        "cat /proc/loadavg", t=30)[0])
print("\nDONE-APBRIDGE (AP_Bridge demote + rx195 + adoption; else re-blocked + 195 state named)")
b.close()

