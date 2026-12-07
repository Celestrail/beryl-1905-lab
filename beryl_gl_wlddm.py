"""beryl_gl_wlddm.py - READ-ONLY. Why WLD's DM 'Initialized'/'EndPoint.ConnectionStatus' read empty.
 [1] WLD liveness truth (single supervised instance? alive in loop?)
 [2] WLD log: Initialized / SSIDReady / defer wifi reload / radio / binding / backend lines
 [3] WLD ODL radio names vs live hostapd/wifi ifaces (the mapping gap)
 [4] DM probe via amx-cli (keep-amxrt discipline + timeout): get WiFi.Initialized + WiFi.EndPoint
 [5] guard + health
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=90):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

def pids(pat):
    out,_ = R("ps | grep " + repr(pat) + " | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)
    return [p for p in out.split() if p.strip().isdigit()]

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=40)[0])

print("\n== [1] WLD liveness truth ==")
print("wld pids:", pids("boot_wld"), "| wld-sups:", R("ps|grep -ac 'run-wld'", t=30)[0].strip())
print(R("ps | grep -aE 'boot_wld|run-wld' | grep -av grep", t=30)[0])
print("wld log tail:", R("tail -8 /var/log/gl-wldsup.log 2>/dev/null; echo ---wld-logger---; "
      "ls /var/log | grep -ai wld", t=40)[0])

print("\n== [2] WLD log: Initialized / SSID / radio / binding ==")
print(R("grep -aniE 'initialized|ssidread|initial ssid|defer wifi|radio|binding|backend|mtkwifi|wpa|nl80211|bind' "
        "/var/log/gl-wldsup.log 2>/dev/null | tail -24", t=50)[0])

print("\n== [3] ODL radio names vs live wifi ifaces ==")
print(R("echo ---ODL-radio-names---; grep -aohiE \"'wlan[0-9a-z]*'|'ra[0-9a-z]+'|'rax[0-9a-z]+'|ifname[^;]*\" "
        "/etc/amx/wld/wld_radio.odl /etc/amx/wld/wld_ssid.odl 2>/dev/null | head -8; "
        "echo ---live-ifaces---; iwinfo 2>/dev/null | grep -aE '^wlan|^ra[0-9]|^rax[0-9]' ; "
        "iw dev 2>/dev/null | grep -aE 'wlan|Interface|phy' | head -12; "
        "echo ---uci-wifi---; uci show wireless 2>/dev/null | grep -aiE 'radio|disabled' | head -8", t=60)[0])

print("\n== [4] DM probe (amx-cli, keep-amxrt, timeout) ==")
print(R("keep-amxrt=$(ps|grep -a 'island/usr/bin/amxrt'|grep -av grep|head -1|awk '{print $1}'); "
        "echo amxrt=$keep-amxrt; export LD_LIBRARY_PATH=/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib; "
        "timeout 20 /opt/mtkmesh/island/usr/bin/amx-cli -s get X_PRPLWARE-COM_WiFi 2>&1 | head -8; "
        "timeout 20 /opt/mtkmesh/island/usr/bin/amx-cli -s get WiFi.Initialized 2>&1 | head -6; "
        "echo ---endpoint---; timeout 20 /opt/mtkmesh/island/usr/bin/amx-cli -s get WiFi.EndPoint 2>&1 | head -10; "
        "pkill -9 -f 'amx-cli' 2>/dev/null; echo amxcli-cleaned=$(ps|grep -ac amx-cli)", t=80)[0])

print("\n== [5] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-WLDDM (Initialized value + EndPoint value + radio-binding gap named -> single ODL/radio fix to reach initialized:true)")
b.close()
