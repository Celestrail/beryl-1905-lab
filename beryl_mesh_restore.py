"""Restore the mesh stack on the open line: find how 4.11.2-op ships gl-mesh (add-on pkg).
[1] WAN/kmwan up? internet? (opkg update needs it; also gl-cloud path)
[2] opkg feed config on this line (GL repo URLs?)
[3] opkg update + install gl-sdk5-mesh (deps auto)
[4] post-install: init scripts present? start gl-mesh + i1905d; ubus up? crash? preconfig? broker bug?
[5] if no WAN: report (user will enable ICS hotspot->eth via netsh, or wait for fiber)
Config-safe; only installs the official GL add-on."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def q(c, t=60, retry=2):
    for a in range(retry+1):
        try:
            b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:45]
            time.sleep(6)

print("== [1] WAN + internet ==")
print("wan iface:", q("uci -q get network.wan.iface 2>/dev/null; uci -q get network.wan.proto 2>/dev/null"))
print("wan up?:", q("ubus call network.interface.wan status 2>/dev/null | grep -aE 'up|ipv4' | head -4 | tr '\\n' ' '")[:200])
print("kmwan up?:", q("ubus call kmwan status 2>/dev/null | head -c 200")[:220].replace("\n"," "))
print("dns+ping:", q("echo > /dev/tcp/8.8.8.8/53 2>/dev/null && echo tcp53-ok || echo no-route; ping -c1 -W2 8.8.8.8 2>&1 | grep -ac 'bytes from' | head -1")[:120])

print("\n== [2] opkg feeds ==")
print(q("cat /etc/opkg.conf 2>/dev/null | head -20; ls /etc/opkg 2>/dev/null; cat /etc/opkg/*list 2>/dev/null | head -10")[:600])

print("\n== [3] opkg update + install gl-sdk5-mesh ==")
upd = q("opkg update 2>&1 | tail -6", t=180)
print("opkg update:", upd[:400])
if "fail" in upd.lower() and "ok" not in upd.lower():
    print(">>> opkg feed unreachable (no WAN?) - ABORT install; need internet (ICS/hotspot) or fiber. NOT flashing anything else.")
    print("available mesh pkgs:", q("opkg search -g 2>/dev/null | grep -aiE 'mesh|i1905|prpl' | head -10") or "(cache stale)")
else:
    print("search mesh pkgs:", q("opkg search 2>/dev/null | grep -aiE '^gl-sdk5-mesh|^i1905d|^prplmesh|^gl-sdk4' | head -12")[:400])
    print("INSTALLING gl-sdk5-mesh ...")
    inst = q("opkg install gl-sdk5-mesh 2>&1 | tail -25", t=300)
    print(inst[:1500])
    time.sleep(10)

print("\n== [4] post-install bring-up ==")
print("init scripts now:", q("ls /etc/init.d/ 2>/dev/null | grep -aiE 'mesh|i1905|beerock' | tr '\\n' ' '") or "(none)")
print("broker.lua now:", q("ls /usr/local/lib/lua/5.4/gl/mesh/broker.lua 2>/dev/null || echo still-absent"))
print("start mesh stack:", q("(/etc/init.d/gl-mesh start || /etc/init.d/i1905d start || echo no-init) 2>&1 | head -6", t=90)[:300])
time.sleep(15)
print("gl-mesh ubus:", q("ubus list 2>/dev/null | grep -ac gl-mesh"), "| i1905d:", q("ubus list 2>/dev/null | grep -ac i1905d"),
      "| crash:", q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null"))
print("gl-mesh status:", q("ubus call gl-mesh status 2>/dev/null | head -c 260").replace("\n"," ")[:280])
print("preconfig module now?", q("ls /usr/local/lib/lua/5.4/gl/mesh/preconfig.lua 2>/dev/null || echo ABSENT"))
print("\n== [5] 195 bridge/ARP still ok? ==")
print(q("ip neigh 2>/dev/null | grep -aiE 'e0:1f:2b|ac:8f:a9' | head -4") or "(none)")
print("DONE-MESH-RESTORE")
