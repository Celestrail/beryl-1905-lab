"""beryl_gl_comtruth.py - READ-ONLY. Settle the COM-object question definitively.
No restarts, no 195 change. Confirms the 195 L2-block, then:
 [0] sanity: 195 still blocked + procs snapshot
 [1] FULL ubus object inventory (all namespaces) + targeted prplware/com/wifi counts
 [2] the prplmesh procs: real cmdlines via /proc/PID/cmdline (busybox ps -o is broken)
 [3] beerocks controller/agent logs: ODL load, COM/DM registration, errors
 [4] gl-mesh log: the COM/WiFiController sub + any 'initialized' transition condition
 [5] who DEFINES X_PRPLWARE-COM_* on disk (island + native prplmesh ODL trees) + who should register
 [6] the AMX hub gl-mesh's amxb-ubus backend actually subscribes on (socket) vs where COM procs register
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def run(c, t=90):
    rc, out, err = b.run(c, timeout=t)
    return out + (("|ERR:"+err if err.strip() else ""))

def procs_matching(needle):
    out = run("for p in $(ps | awk '{print $1}' | grep -E '^[0-9]+$'); do "
              "c=$(tr '\\0' ' ' </proc/$p/cmdline 2>/dev/null); "
              "case \"$c\" in *$needle*) echo $p: $c;; esac; done")
    return out

print("== [0] sanity: 195 block + proc snapshot ==")
print(run("echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
          "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null)"))

print("\n== [1] FULL ubus object inventory (namespaces) ==")
inv = run("ubus list 2>/dev/null | sort")
objs = [l for l in inv.splitlines() if l.strip()]
print("total ubus objects:", len(objs))
for key in ("prplware","COM","com_","WiFi","Device","network","topology","i1905","X_"):
    hits = [o for o in objs if key.lower() in o.lower()]
    print("  %s=%d : %s" % (key, len(hits), " ".join(hits[:12])))
print("  -- non-standard objects (sample) --")
print("  " + " ".join([o for o in objs if not o.startswith(("gl","hotplug","hostapd","cellular","dhcp","dnsmasq","luci","file","log","iwinfo","wireless"))][:40]))

print("\n== [2] prplmesh / beerocks procs (real cmdlines) ==")
print(procs_matching("prplmesh"))
print("beerocks procs:")
print(procs_matching("beerocks"))
print("amxrt procs:")
print(procs_matching("amxrt"))

print("\n== [3] beerocks controller/agent logs ==")
print(run("ls -la /tmp/beerocks/logs/ 2>/dev/null; echo ---CTRL---; "
          "grep -aiE 'odl|COM|regist|DM|wifi.*controller|error|fail' /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null | tail -25; "
          "echo ---AGENT---; grep -aiE 'odl|COM|regist|DM|error|fail' /tmp/beerocks/logs/beerocks_agent.log 2>/dev/null | tail -25"))

print("\n== [4] gl-mesh log: COM/WiFiController sub + init condition ==")
print(run("grep -aE 'COM|WiFiController|initialized|wait i1905d|subscri' /var/log/gl-mesh 2>/dev/null | tail -20"))

print("\n== [5] who DEFINES X_PRPLWARE-COM_* on disk ==")
print("native /opt/prplmesh ODL trees:")
print(run("find /opt/prplmesh -name '*.odl' 2>/dev/null | head -30"))
print("grep X_PRPLWARE-COM in native prplmesh ODLs:")
print(run("grep -rl 'X_PRPLWARE-COM' /opt/prplmesh 2>/dev/null | head; "
          "grep -rhoE 'X_PRPLWARE-COM_[A-Za-z]+' /opt/prplmesh 2>/dev/null | sort -u | head"))
print("island prplmesh COM ODLs:")
print(run("grep -rhoE 'X_PRPLWARE-COM_[A-Za-z]+' /opt/mtkmesh/island/opt/prplmesh 2>/dev/null | sort -u | head"))
print("which daemon registers COM (strings in beerocks binaries):")
print(run("grep -l 'X_PRPLWARE-COM' /opt/prplmesh/bin/beerocks_controller /opt/prplmesh/bin/beerocks_agent 2>/dev/null; "
          "strings -a /opt/prplmesh/bin/beerocks_controller 2>/dev/null | grep -aE 'X_PRPLWARE-COM_WiFiController|COM_WiFiController|amx.*register|odl.*load' | head -12"))

print("\n== [6] AMX hub socket gl-mesh subscribes on vs COM procs ==")
print("gl-mesh amx backend uri (from log):")
print(run("grep -aoE 'uri ubus:[^ ]+' /var/log/gl-mesh 2>/dev/null | sort -u | head"))
print("live unix sockets (amx/ubus/com):")
print(run("ls -la /var/run/ubus/ubus.sock /tmp/beerocks/uds_broker /var/run/pwhm_usp.sock 2>/dev/null; "
          "ss -xlp 2>/dev/null | grep -aE 'amx|com|ubus|pwhm|beerocks' | head"))

print("\nDONE-COMTRUTH (names the exact COM-object provider + why it's absent -> the single bridge or a gl-mesh-side config change)")
b.close()
