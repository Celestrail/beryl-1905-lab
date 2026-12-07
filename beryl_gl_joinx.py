"""beryl_gl_joinx.py - RUN THE 195 JOIN EXPERIMENT now that the GL stack is up.
 195 is reachable at 8.195 (br-lan). Crash-guarded: 195 L2-blocked until the window.
 [0] guard + dump nft table
 [1] unblock 195
 [2] read 195 @8.195 state (workMode, onboard, root_info) BEFORE
 [3] fire factory reset (restore_glb) at 8.195 -> 195 reboots, i1905d emits AP_AUTOCONFIG SEARCH
 [4] watch Beryl ~3 min: i1905d RX 195 frames (0x0007 search / 0x0000 topo), open-controller
     agents, gl-mesh onboarding log (add-node / onbd), 195 fronthail (MAC_26) assoc via iw
 [5] decision: adopted? keep open vs re-block. crash-guard re-blocks on any new bad-arg.
 [6] health
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import requests, urllib3
urllib3.disable_warnings()

b = BerylSSH()
def R(cmd, t=120):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

def oob195(path, method="GET", data=None):
    base = "https://192.168.8.195"
    try:
        if method == "GET":
            r = requests.get(base + path, verify=False, timeout=12, headers={"User-Agent": "Dalvik/2.1.0"})
        else:
            r = requests.post(base + path, data=data, verify=False, timeout=12,
                              headers={"User-Agent": "Dalvik/2.1.0", "Content-Type": "application/x-www-form-urlencoded"})
        return r.status_code, r.text[:200]
    except Exception as e:
        return "ERR", str(e)[:80]

print("== [0] guard + dump ==")
ba0 = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=30)[0].strip()
blocked0 = R("nft list tables 2>/dev/null | grep -ac gl_195block", t=30)[0].strip()
R("nft list table inet gl_195block > /tmp/gl_195block.nft 2>/dev/null; echo dump-lines=$(wc -l < /tmp/gl_195block.nft)", t=30)
print("badarg0=", ba0, "blocked0=", blocked0)

print("\n== [1] unblock 195 ==")
R("nft delete table inet gl_195block 2>/dev/null; echo now-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block)", t=30)

print("\n== [2] 195 state @8.195 (before) ==")
print("chk:", oob195("/login_app.cgi?chk")[1])
print("workMode:", oob195("/whw_beacon_mode_app_status_web_app.cgi?getWorkMode")[1])
print("root_info:", oob195("/whw_beacon_status_app.cgi?rootInfo=1")[1][:150])

print("\n== [3] fire factory reset @8.195 ==")
# login first for session + csrf
code, txt = oob195("/login_web_app.cgi", "POST", {"userName": "admin", "password": "__PSK_CANDIDATE__"})
print("login:", code, txt[:80])
code, txt = oob195("/restore_web_app.cgi?restore_glb", "GET")
print("RESET ->", code, txt[:80])

print("\n== [4] Beryl adoption watch (~3min) ==")
rx0 = R("grep -ac 'e0:1f:2b' /var/log/i1905d.log", t=30)[0].strip()
for i in range(12):
    time.sleep(15)
    snap = R("echo t+%d badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh) rx195=$(grep -ac 'e0:1f:2b' /var/log/i1905d.log) "
             "open-agents=$(prplmesh_cli -c status 2>/dev/null | grep -a 'Agents connected' | head -1 | tr -d ' ') "
             "fronthail=$(iw dev rax3 station dump 2>/dev/null | grep -ac 'e0:1f:2b') gl-init=$(ubus call gl-mesh status 2>/dev/null|grep -ac 'initialized. *true')"
             % ((i+1)*15), t=40)[0].strip()
    print(snap.replace("\n", " | "))
    # crash-guard: re-block on any new bad-arg
    if int(R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=30)[0].strip()) > int(ba0):
        print("!! new bad-arg - RE-BLOCKING")
        R("nft -f /tmp/gl_195block.nft 2>/dev/null; echo re-blocked=$(nft list tables|grep -ac gl_195block)", t=30)
        break

print("\n-- gl-mesh onboarding lines --")
print(R("grep -a 'add_node\\|add node\\|onbd\\|onboarding\\|node_mngt\\|new_join' /var/log/gl-mesh | tail -12", t=40)[0])
print("-- i1905d 195 frames (last 8) --")
print(R("grep -a 'e0:1f:2b' /var/log/i1905d.log | tail -8", t=40)[0])
print("-- 195 fronthail assoc --")
print(R("iw dev rax3 station dump 2>/dev/null | grep -B1 -A3 'e0:1f:2b' | head -20; iw dev wlan0 station dump 2>/dev/null | grep -ac 'e0:1f:2b'", t=40)[0])
print("-- open controller --")
print(R("prplmesh_cli -c status 2>&1 | head -14", t=40)[0])
print("-- gl-mesh init + topology --")
print(R("ubus call gl-mesh status 2>/dev/null | grep -a 'initialized'; ubus call gl-mesh get_topology 2>&1 | head -14", t=40)[0])

print("\n== [5] decision ==")
adopted = ("true" in R("ubus call gl-mesh status 2>/dev/null", t=30)[0].replace(" ","").lower()) or \
          (int(R("grep -ac 'e0:1f:2b' /var/log/i1905d.log", t=30)[0].strip()) > int(rx0))
print("adopted-or-rx:", adopted)
print("re-blocking (guard)")
R("nft -f /tmp/gl_195block.nft 2>/dev/null; echo now-blocked=$(nft list tables|grep -ac gl_195block)", t=30)

print("\n== [6] health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-JOINX (rx195 + open-agents-up + gl-mesh add-node/initialized = 195 adopted; else re-blocked + stall named)")
b.close()


