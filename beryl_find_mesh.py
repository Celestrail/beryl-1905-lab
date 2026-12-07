"""NEW open line (25.12.6): locate + start the mesh stack that didn't auto-start.
[1] where is gl-mesh now? binaries/init/opkg/find
[2] is there a mesh opkg package on this line? (name may differ: gl-sdk5-mesh / prplmesh / gl-mesh)
[3] why no auto-start? /var/log/messages + dmesg for mesh/i1905
[4] try to start it manually (init.d) if present; check ubus + log after
[5] confirm PC access path still alive (195 bridge lease for e4:54:e8 + Beryl reachable)
No destructive change."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def q(c, t=40, retry=2):
    for a in range(retry+1):
        try:
            b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:45]
            time.sleep(6)

print("== [0] Beryl still reachable? ==")
print("up:", q("uptime | sed 's/.*, up //; s/, load.*//'"), "| gl-mesh ubus:", q("ubus list 2>/dev/null | grep -ac gl-mesh"))

print("\n== [1] locate gl-mesh / i1905 / beerocks on new line ==")
print("init.d mesh/i1905/gl scripts:", q("ls /etc/init.d/ 2>/dev/null | grep -aiE 'mesh|i1905|beerock|prpl|gl-' | tr '\\n' ' '") or "(none)")
print("find gl-mesh binary:", q("find /usr/bin /usr/sbin /usr/local -name 'gl-mesh*' 2>/dev/null | head -5") or "(none)")
print("find i1905d:", q("find / -name 'i1905d*' 2>/dev/null | head -5") or "(none)")
print("find broker/mesh lua:", q("find / -name 'broker.lua' -o -name 'mesh_core.lua' 2>/dev/null | head -5") or "(none)")

print("\n== [2] mesh opkg packages on this line ==")
print("opkg info dir (mesh/beerock/prpl/gl-sdk5):", q("ls /usr/lib/opkg/info/ 2>/dev/null | grep -aiE 'mesh|beerock|prpl|sdk5|gl-sdk' | tr '\\n' ' '") or "(none)")
print("opkg list-installed:", q("opkg list-installed 2>/dev/null | grep -aiE 'mesh|beerock|prpl|sdk5' | head -10") or "(opkg n/a)")
print("amx/eco present:", q("which eco amxrt amx 2>/dev/null | tr '\\n' ' '") or "(none)")

print("\n== [3] why no auto-start ==")
print("messages (mesh/i1905/gl-mesh/eco):", q("grep -aiE 'gl-mesh|i1905|beerock|mesh|eco' /var/log/messages 2>/dev/null | tail -12 | cut -c1-150") or "(none)")
print("procd gl-mesh instance:", q("ubus call service list '{}' 2>/dev/null | grep -aiE 'gl-mesh|i1905' | head -4") or "(n/a)")

print("\n== [4] try manual start ==")
print(q("test -x /etc/init.d/gl-mesh && echo 'has gl-mesh init' || echo 'NO gl-mesh init'; "
        "test -x /etc/init.d/i1905d && echo 'has i1905d init' || echo 'NO i1905d init'"))
# only start if the init script exists; capture output
print("start attempt:", q("/etc/init.d/gl-mesh start 2>&1 | head -10", t=60)[:300])
time.sleep(8)
print("after start -> gl-mesh ubus:", q("ubus list 2>/dev/null | grep -ac gl-mesh"),
      "| i1905d ubus:", q("ubus list 2>/dev/null | grep -ac i1905d"),
      "| crash:", q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null"))
print("gl-mesh log tail:", q("tail -8 /var/log/gl-mesh 2>/dev/null | cut -c1-150") or "(no log)")

print("\n== [5] PC access path (195 bridge) still alive? ==")
print("my PC lease (e4:54:e8 / 8.2xx):", q("cat /tmp/dhcp.leases 2>/dev/null | grep -aiE 'e4:54:e8|8\\.2[0-9][0-9]' | head -6") or "(none)")
print("195 ARP:", q("ip neigh 2>/dev/null | grep -aiE 'e0:1f:2b' | head -3") or "(none)")
print("DONE-LOCATE")
