"""beryl_gl_195side.py - make 195 the active joiner.
 [A] PC-side: is Ethernet4 still 18.4? can we reach 18.1?
 [B] 195 OOB @18.1: fresh login, chk (onboard/gwstatus), workMode, root_info, beacon_detail
 [C] if OOB-ROOT/RGW: fire demote (correct payload: whw_beacon_mode_app_web_app.cgi,
     csrf + act=setWorkMode&brEnable=1); verify workMode flips
 [D] armed Beryl window: unblock (dump-guarded), watch i1905d RX for e0:1f:2b x 90s,
     open-controller agents, gl-mesh add-nodes/initialized/topology
 [E] close or keep open; health
"""
import os, sys, time, subprocess
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

DUMP = "/tmp/gl_195block.nft"
b = BerylSSH()
def R(cmd, t=120):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

def psp(cmd, t=30):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=t)
    return (r.stdout + r.stderr).strip()

print("== [A] PC-side reachability to 195 OOB ==")
ip4 = psp("(Get-NetIPAddress -InterfaceAlias 'Ethernet4' -ErrorAction SilentlyContinue | Select-Object -ExpandProperty IPAddress)")
print("Ethernet4 IP:", ip4 or "(none)")
for host in ("192.168.18.1", "192.168.8.1"):
    print("ping", host, ":", "OK" if "TTL" in psp("ping -n 1 -w 1200 " + host) else "FAIL")

print("\n== [B] 195 OOB state @18.1 ==")
w = Beacon2("192.168.18.1", "admin", "__PSK_CANDIDATE__")
logged = False
try:
    logged = w.login()
except Exception as ex:
    print("OOB login ERR:", str(ex)[:100])
print("oob-login:", logged)
workmode = None
if logged:
    r = w.s.get(w.base + "/login_app.cgi?chk", timeout=12)
    print("chk:", r.text.split("\r\n\r\n", 1)[-1][:160].replace("\n", " "))
    r = w.s.get(w.base + "/whw_beacon_mode_app_status_web_app.cgi?getWorkMode", timeout=12)
    print("workMode:", r.text.split("\r\n\r\n", 1)[-1][:120])
    workmode = r.text
    r = w.s.get(w.base + "/whw_meshstatus_app.cgi", timeout=12)
    body = r.text.split("\r\n\r\n", 1)[-1]
    print("root_info:", [l for l in body.splitlines() if "RootMacAddress" in l or "OnboardStatus" in l][:3])

print("\n== [C] demote 195 -> AP_Bridge (known-good payload) ==")
demoted = False
if logged and workmode and ("RGW" in workmode or "ROOT" in workmode):
    r = w.s.post(w.base + "/whw_beacon_mode_app_web_app.cgi",
                 data={"csrf_token": w.token, "act": "setWorkMode", "brEnable": "1"}, timeout=20)
    print("demote ->", r.status_code, r.text.split("\r\n\r\n", 1)[-1][:140])
    print("(195 likely reboots ~45s; waiting 50s)")
    time.sleep(50)
    w2 = Beacon2("192.168.18.1", "admin", "__PSK_CANDIDATE__")
    try:
        ok2 = w2.login()
    except Exception as ex:
        ok2 = False
        print("re-login ERR:", str(ex)[:80])
    if ok2:
        r = w2.s.get(w2.base + "/whw_beacon_mode_app_status_web_app.cgi?getWorkMode", timeout=12)
        print("workMode-now:", r.text.split("\r\n\r\n", 1)[-1][:120])
        demoted = "AP_Bridge" in r.text or "Beacon" in r.text
    w.close()
elif not logged:
    print("195 OOB unreachable - needs re-cable / power cycle at 18.1; window below still worth one 90s look")
else:
    print("workMode already non-ROOT -> joiner-side may be armed; proceed to window")

print("\n== [D] armed Beryl window (90s): unblock, watch 195 frames ==")
ba0 = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=30)[0].strip()
blk = R("nft list tables | grep -ac gl_195block", t=30)[0].strip()
if blk == "1":
    print(R("nft list table inet gl_195block > %s; nft delete table inet gl_195block; "
            "echo now-blocked=$(nft list tables | grep -ac gl_195block)" % DUMP, t=40)[0])
rx0 = R("grep -ac 'e0:1f:2b' /var/log/i1905d.log", t=30)[0].strip()
crashed = False
for i in range(6):
    time.sleep(15)
    ba = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=30)[0].strip()
    rx = R("grep -ac 'e0:1f:2b' /var/log/i1905d.log", t=30)[0].strip()
    ag = R("grep -ac 'Agents connected' /tmp/beerocks/logs/beerocks_controller.log", t=30)[0].strip()
    print("t+%2d rx195=%s (was %s) open-agents=%s badarg=%s" % ((i+1)*15, rx, rx0, ag, ba))
    if ba != ba0:
        crashed = True
        break

st = R("ubus call gl-mesh status 2>/dev/null", t=40)[0]
print("initialized:", "true" if '"initialized": true' in st else "false")
print("topology:", R("ubus call gl-mesh get_topology 2>&1 | head -12", t=40)[0][:400])
if R("grep -a 'e0:1f:2b' /var/log/i1905d.log | tail -6", t=30)[0].strip():
    print("--195 RX lines--")
    print(R("grep -a 'e0:1f:2b' /var/log/i1905d.log | tail -8", t=30)[0])

print("\n== [E] close or keep ==")
adopted = "Command failed" not in R("ubus call gl-mesh get_topology 2>&1", t=30)[0]
if crashed or not (adopted or R("grep -ac 'e0:1f:2b' /var/log/i1905d.log", t=30)[0].strip() not in ("0",)):
    print("re-blocking")
    print(R("nft -f %s; echo now-blocked=$(nft list tables | grep -ac gl_195block)" % DUMP, t=40)[0])
else:
    print("195 frames / adoption seen - LEAVING UNBLOCKED for stability check")
print("\n== [F] health ==")
print(R("cat /proc/loadavg; free | head -2 | cut -c1-56", t=30)[0])
print("\nDONE-195SIDE (demote + rx195 + adoption; else 195 side is the gap: re-cable/PBC/reset)")
b.close()

