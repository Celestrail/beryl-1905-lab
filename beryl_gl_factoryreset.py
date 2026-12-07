"""beryl_gl_factoryreset.py - fire 195's factory reset @8.195 (join only happens at reset),
then watch Beryl adopt it. Crash-guarded; re-blocks on new badarg or no adoption.
 [0] guard: baseline + dump block table
 [1] unblock 195 (PC->195 web crosses Beryl's br-lan fwd; 1905 frames need it too)
 [2] PC -> 195 @8.195: login, confirm workMode, FIRE reset:
        POST /restore_web_app.cgi?restore_glb  (proven recipe -> 200 'done reboot')
 [3] wait for 195 reboot (~90s), confirm it's back (8.195 or 18.1), read chk/workMode
 [4] Beryl watch 15s x 12: i1905d RX e0:1f:2b (0x0007 SEARCH), 0x0008 reply,
     open-ctrl 'Agents connected', gl-mesh add nodes / initialized / get_topology
     crash guard: new badarg -> immediate re-block
 [5] close/keep window
 [6] health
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

print("== [0] guard + baseline ==")
ba0 = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=30)[0].strip()
blk = R("nft list tables | grep -ac gl_195block", t=30)[0].strip()
print(R("nft list table inet gl_195block > %s 2>/dev/null; echo dump=$(wc -l < %s) badarg0=%s blocked=%s"
        % (DUMP, DUMP, ba0, blk), t=40)[0])

print("\n== [1] unblock 195 ==")
if blk == "1":
    print(R("nft delete table inet gl_195block; echo now-blocked=$(nft list tables|grep -ac gl_195block)", t=30)[0])
time.sleep(3)

print("\n== [2] fire factory reset at 8.195 ==")
fired = False
w = Beacon2("192.168.8.195", "admin", "__PSK_CANDIDATE__")
try:
    lg = w.login()
    print("login:", str(lg)[:100])
    if lg:
        r = w.s.get(w.base + "/whw_beacon_mode_app_status_web_app.cgi?getWorkMode", timeout=15)
        print("workMode:", r.text.split("\r\n\r\n",1)[-1][:100])
        r = w.s.post(w.base + "/restore_web_app.cgi?restore_glb",
                     data={"csrf_token": w.token}, timeout=30)
        print("RESET ->", r.status_code, r.text.split("\r\n\r\n",1)[-1][:120])
        fired = ("done" in r.text.lower() or "reboot" in r.text.lower() or r.status_code == 200)
except Exception as ex:
    print("reset fire FAILED:", str(ex)[:120])

print("\n== [3] wait 90s for 195 reboot + return ==")
time.sleep(90)
back = None
for cand in ("192.168.8.195", "192.168.18.1"):
    p = subprocess.run("ping -n 1 -w 1500 " + cand, shell=True, capture_output=True, text=True, timeout=25)
    if "TTL" in p.stdout:
        back = cand
        break
print("195 back at:", back or "NONE (still rebooting? re-check later)")
if back:
    try:
        w2 = Beacon2(back, "admin", "__PSK_CANDIDATE__")
        ok2 = w2.login()
        print("re-login:", str(ok2)[:80])
        if ok2:
            r = w2.s.get(w2.base + "/login_app.cgi?chk", timeout=15)
            print("chk:", r.text.split("\r\n\r\n",1)[-1][:160].replace("\n"," "))
            r = w2.s.get(w2.base + "/whw_beacon_mode_app_status_web_app.cgi?getWorkMode", timeout=15)
            print("workMode:", r.text.split("\r\n\r\n",1)[-1][:100])
    except Exception as ex:
        print("post-reset read failed:", str(ex)[:100])

print("\n== [4] Beryl adoption watch (15s x 12) ==")
rx0 = R("grep -ac 'e0:1f:2b' /var/log/i1905d.log", t=30)[0].strip()
crashed = False
for i in range(12):
    time.sleep(15)
    ba = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=30)[0].strip()
    rx = R("grep -ac 'e0:1f:2b' /var/log/i1905d.log", t=30)[0].strip()
    ag = R("grep -ac 'Agents connected' /tmp/beerocks/logs/beerocks_controller.log", t=30)[0].strip()
    init = R("ubus call gl-mesh status 2>/dev/null | grep -a '\"initialized\"' | tr -d ' '", t=30)[0].strip()
    print("t+%2d rx195=%s open-agents=%s badarg=%s init=%s" % ((i+1)*15, rx + "(was " + rx0 + ")", ag, ba, init))
    if ba not in (ba0, "0"):
        crashed = True
        print(">>> CRASH-GUARD: badarg %s -> %s, re-blocking now" % (ba0, ba))
        break
print("--195 RX lines--")
print(R("grep -a 'e0:1f:2b' /var/log/i1905d.log | tail -10", t=30)[0])
print("--i1905d last lines--")
print(R("tail -8 /var/log/i1905d.log", t=30)[0])
print("--gl-mesh adoption--")
print(R("grep -aE 'add_node|add nodes|onboard|Agent.Info|initialized|topology' /var/log/gl-mesh | tail -10", t=40)[0])
topo = R("ubus call gl-mesh get_topology 2>&1", t=40)[0]
print("topology:", topo[:500])

print("\n== [5] close/keep ==")
adopted = "e0:1f:2b" in topo
if crashed or not adopted:
    print("re-blocking (crashed=%s adopted=%s)" % (crashed, adopted))
    print(R("nft -f %s; echo now-blocked=$(nft list tables|grep -ac gl_195block)" % DUMP, t=40)[0])
else:
    print("ADOPTED - leaving unblocked for stability")
print("\n== [6] health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=30)[0])
print("\nDONE-FACTORYRESET (fired=%s; rx195>0 + add-nodes/initialized + topology = 195 joined)" % fired)
b.close()

