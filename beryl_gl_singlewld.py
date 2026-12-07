"""beryl_gl_singlewld.py - fix the 4-way WLD collision: ONE supervisor, ONE WLD.
 [0] guard + enumerate all supervisors/WLDs
 [1] kill ALL run-wld.sh + boot_wld + gl + i19 + amxrt to ZERO (self-safe bracket pkill by pid)
 [2] start ordered chain ONCE (devinfo -> wld(supervisor) -> i1905d -> gl-mesh)
 [3] verify WLD=1 sup=1 gl=1 i19=1; COM stable; gl-mesh sub + initialized
 [4] WLD real ODL/engine log: Initialized / SSIDReady / InitialSSIDSynced / radio binding /
     which ifaces WLD binds (mtkwifi backend) - name the radio-mapping gap if still not true
 [5] guard + health
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=120):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    out,_ = R("ps | grep " + repr(pat) + " | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)
    return [p for p in out.split() if p.strip().isdigit()]

print("== [0] guard + enumerate ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=40)[0])
print("before:", {k: pids(k) for k in ("run-wld","boot_wld","boot_glmesh","boot_i1905d","island/usr/bin/amxrt")})

print("\n== [1] kill ALL to zero ==")
allp = (pids("run-wld")+pids("boot_wld")+pids("boot_glmesh")+pids("boot_i1905d")+pids("island/usr/bin/amxrt"))
for pid in allp:
    R("kill -9 " + pid, t=15)
R("pkill -9 -f 'opt/mtkmesh/boot_' 2>/dev/null; pkill -9 -f 'opt/mtkmesh/run-' 2>/dev/null; "
  "pkill -9 -f 'opt/mtkmesh/island/usr/sbin' 2>/dev/null; pkill -9 -f 'opt/mtkmesh/island/usr/bin/amxrt' 2>/dev/null; "
  "pkill -9 -f 'amx-cli' 2>/dev/null; sleep 3", t=40)
print("zeroed:", {k: pids(k) for k in ("run-wld","boot_wld","boot_glmesh","boot_i1905d","island/usr/bin/amxrt")})

print("\n== [2] ordered start ONCE ==")
for cmd in ("setsid sh /opt/mtkmesh/run-devinfo.sh >>/var/log/gl-run-devinfo.log 2>&1 </dev/null &",
            "setsid sh /opt/mtkmesh/run-wld.sh >>/var/log/gl-wldsup.log 2>&1 </dev/null &",
            "setsid sh /opt/mtkmesh/run-i1905d.sh >>/var/log/gl-run-i1905d.log 2>&1 </dev/null &",
            "setsid sh /opt/mtkmesh/run-glmesh.sh >>/var/log/gl-run-glmesh.log 2>&1 </dev/null &"):
    R(cmd, t=20); time.sleep(8)
time.sleep(20)
print("after:", {k: pids(k) for k in ("run-wld","boot_wld","boot_glmesh","boot_i1905d","island/usr/bin/amxrt")})
print("COM:", R("ubus list 2>/dev/null | grep -ac X_PRPLWARE-COM", t=30)[0].strip(),
      "WiFi:", R("ubus list 2>/dev/null | grep -ac '^WiFi'", t=30)[0].strip())

print("\n== [3] gl-mesh sub + initialized ==")
print(R("grep -a 'subscription active' /var/log/gl-mesh | tail -1; "
        "ubus call gl-mesh status 2>/dev/null | grep -a '\"initialized\"' | tr -d ' '", t=40)[0])

print("\n== [4] WLD real log: Initialized/SSID/radio-binding ==")
# find the WLD engine log (supervisor stdout = gl-wldsup.log; ODL engine may log to gl-wld.log / gl-mesh-wld)
print(R("for f in gl-wldsup.log gl-wld.log gl-mesh-wld gl-run-wld.log; do "
        "echo === /var/log/$f; grep -aniE 'initialized|ssidread|initial ssid|SSIDReady|defer wifi|bind|radio|mtkwifi|wpa|nl80211|no radio|failed' /var/log/$f 2>/dev/null | tail -8; done", t=60)[0])
print(R("echo ---wld-bound-ifaces---; grep -aniE 'wlan|rax|ifname|iface' /var/log/gl-wldsup.log 2>/dev/null | tail -8", t=40)[0])

print("\n== [5] settle 30s then re-read initialized ==")
time.sleep(30)
print("COM:", R("ubus list 2>/dev/null | grep -ac X_PRPLWARE-COM", t=30)[0].strip(),
      "gl-init:", R("ubus call gl-mesh status 2>/dev/null | grep -a '\"initialized\"' | tr -d ' '", t=40)[0].strip())
print(R("ubus call gl-mesh get_topology 2>&1 | head -6", t=40)[0])

print("\n== [6] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-SINGLEWLD (WLD=1 + sub active + initialized:true = 195 reset-window -> adoption; else radio-gap named)")
b.close()
