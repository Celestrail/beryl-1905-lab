"""Post-flash Beryl health pass on 4.11.2-op (25.12.6 open line).
[1] full service state: gl-mesh/i1905d/beerocks/procd; versions; opkg gl-sdk5-mesh (new naming?)
[2] settings restoration audit: gl-mesh UCI (onboard/ts), wireless SSIDs (all), glfan, adguardhome,
    gl-cloud, kmwan/WAN, ts-VLANs actually bound (br-guest 4002 / br-iot 4003), NAS, AdGuard running
[3] onboarding capability on NEW line: does gl.mesh.preconfig exist now? does onbd scan work?
    is the ffi-guard still needed? (fresh log, crash count)
[4] 195 state via bridge (195 still AP_Bridge => PC still has Beryl access over Ethernet)
Read-only, no state change."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def q(c, t=40, retry=2):
    for a in range(retry+1):
        try:
            b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:50]
            time.sleep(6)

print("== [1] service state + versions ==")
print("uptime:", q("uptime | sed 's/.*, up //; s/, load.*//'"))
print("openwrt_release:", q("cat /etc/openwrt_release 2>/dev/null | grep -aE 'RELEASE|REVISION|TARGET' | head -3 | tr '\\n' ' '"))
print("kernel:", q("uname -r"))
print("gl-mesh ubus:", q("ubus list 2>/dev/null | grep -a mesh | head -5"))
print("procd gl-mesh/i1905d state:", q("for s in gl-mesh i1905d; do echo \"$s: $(ubus call service list 2>/dev/null | grep -aE '\\\"$s' | head -1)\"; done") or "(ubus service list n/a)")
print("ps gl-mesh/i1905/beerocks:", q("ps 2>/dev/null | grep -aiE 'gl-mesh|i1905|beerocks|prplmesh' | grep -av grep | head -8") or "(none visible)")
print("gl-sdk5-mesh opkg:", q("opkg list-installed 2>/dev/null | grep -aiE 'gl-sdk5-mesh|prplmesh|beerocks' | head -5") or "(opkg list n/a)")
print("gl-mesh pkg file:", q("grep -aiE '^Package|^Version' /usr/lib/opkg/info/gl-sdk5-mesh.control 2>/dev/null | head -3") or "(no .control - naming changed?)")
print("crash count (new log):", q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "n/a")
print("gl-mesh log tail:", q("tail -8 /var/log/gl-mesh 2>/dev/null | cut -c1-160") or "(no log yet)")

print("\n== [2] settings restoration audit ==")
print("gl-mesh UCI:", q("uci show gl-mesh 2>/dev/null | head -12 | tr '\\n' ' '")[:400])
print("wireless SSIDs (all ifaces):", q("uci show wireless 2>/dev/null | grep -aE 'ssid' | head -10 | tr '\\n' ' '")[:300])
print("ts-VLANs bound?:", q("bridge link show 2>/dev/null | grep -aiE 'br-guest|br-iot' | head -4; bridge vlan 2>/dev/null | grep -aE '4002|4003' | head -4") or "(check)")
print("glfan:", q("uci show glfan 2>/dev/null | head -3 | tr '\\n' ' '"))
print("adguardhome running:", q("ps 2>/dev/null | grep -ai adguard | grep -av grep | head -2") or "(not running)")
print("gl-cloud/kmwan/WAN:", q("uci -q get gl-cloud.@global[0].enabled; uci -q get kmwan.@kmwan[0].enabled; uci -q get network.wan.iface 2>/dev/null; echo wan-ifup=$(ifup -a 2>/dev/null | head -1)"))
print("NAS:", q("ls /etc/config/gl_nas 2>/dev/null | head -2") or "(none)")

print("\n== [3] onboarding capability on NEW line ==")
print("preconfig module present?", q("ls /usr/local/lib/lua/5.4/gl/mesh/preconfig.lua 2>/dev/null || find /usr/local/lib/lua -name 'preconfig*' 2>/dev/null | head -3") or "ABSENT")
print("gl-mesh onboarding fields:", q("ubus call gl-mesh status 2>/dev/null | grep -aE 'onbd|onboard|scan' | head -6 | tr '\\n' ' '") or "(gl-mesh ubus not up yet)")
print("i1905d RX/TX sample:", q("tail -4 /var/log/i1905d.log 2>/dev/null | cut -c1-130") or "(none)")

print("\n== [4] 195 bridge path (keep PC's Beryl access) ==")
print("195 ARP:", q("ip neigh 2>/dev/null | grep -aiE 'e0:1f:2b|ac:8f:a9' | head -4") or "(none)")
print("my PC lease on Beryl:", q("cat /tmp/dhcp.leases 2>/dev/null | grep -ai '8.227\\|bc:fd:0c' | head -2") or "(n/a)")
print("DONE-POSTFLASH")
