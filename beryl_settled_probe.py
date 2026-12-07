"""After boot settles: the 3 decisions for the open line.
[1] gl-mesh up + stable? (ubus, crash count, log) - wait/poll up to ~3min
[2] Is the broker.lua ffi-copy bug STILL present on this line's modules?
    (ls broker.lua, head hex = LuaT bytecode?, does mesh_core/broker exist)
[3] Is gl.mesh.preconfig STILL absent? (admission gate)
[4] My PC lease on Beryl (8.227/8.23x) still there? 195/193 ARP?
No state change."""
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

print("== [1] gl-mesh up + stable (poll up to 3min) ==")
up=False
for i in range(12):
    n = q("ubus list 2>/dev/null | grep -ac gl-mesh", t=30)
    crash = q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30)
    if n == "CONNFAIL" or crash == "CONNFAIL":
        print(" +%2ds ssh drop, retrying" % (15*(i+1))); time.sleep(15); continue
    if n == "1": up=True
    print(" +%2ds gl-mesh_up=%s crash=%s" % (15*(i+1), n, crash))
    if up: break
    time.sleep(15)
print("gl-mesh status:", q("ubus call gl-mesh status 2>/dev/null | head -c 260").replace("\n"," ")[:300])
print("i1905d up:", q("ubus list 2>/dev/null | grep -ac i1905d"))

print("\n== [2] broker.lua bug still here? ==")
print("gl-mesh lua dir:", q("ls /usr/local/lib/lua/5.4/gl/mesh/ 2>/dev/null | head -30 | tr '\\n' ' '")[:300])
print("broker.lua head hex:", q("head -c 4 /usr/local/lib/lua/5.4/gl/mesh/broker.lua 2>/dev/null | od -An -tx1") or "(none)")
print("broker.lua present:", q("test -f /usr/local/lib/lua/5.4/gl/mesh/broker.lua && echo yes || echo no"))
print("core.lua present:", q("test -f /usr/local/lib/lua/5.4/gl/mesh/core.lua && echo yes || echo no"))
print("any ffi.copy in broker strings:", q("strings /usr/local/lib/lua/5.4/gl/mesh/broker.lua 2>/dev/null | grep -ac 'copy'") or "(binary/none)")

print("\n== [3] preconfig still absent? ==")
print(q("ls /usr/local/lib/lua/5.4/gl/mesh/preconfig.lua 2>/dev/null || find /usr/local/lib/lua /usr/lib/lua -name 'preconfig.lua' 2>/dev/null | head -3") or "ABSENT")

print("\n== [4] my PC lease + 195/193 ==")
print("my leases (8.2xx + bc:fd:0c):", q("cat /tmp/dhcp.leases 2>/dev/null | grep -aiE '8\\.2[0-9][0-9]|bc:fd:0c|e0:1f:2b|ac:8f:a9' | head -6") or "(none)")
print("ARP 195/193:", q("ip neigh 2>/dev/null | grep -aiE 'e0:1f:2b|ac:8f:a9' | head -4") or "(none)")
print("DONE-SETTLED")
