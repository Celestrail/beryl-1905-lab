"""beryl_gl_initgate.py - name gl-mesh's final 'initialized' gate (195 stays blocked).
 [1] gl-mesh UCI options
 [2] i1905d: did it reply 0x0008 to 195's 0x0007? TX lines 09:58-10:00
 [3] controller/core/main strings around 'initialized' (how it's set)
 [4] probe gl-mesh entry methods: refresh_topology / notify_topology_now / onbd_scan_status /
     trigger_onbd_scan; watch status.initialized + get_topology for 60s
 [5] guard + health
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def R(cmd, t=120):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh) "
        "gl=$(ps|grep -ac boot_glmesh) i19=$(ps|grep -ac boot_i1905d)", t=40)[0])

print("\n== [1] gl-mesh UCI ==")
print(R("cat /etc/config/gl-mesh 2>/dev/null | grep -av '^#'", t=30)[0])

print("\n== [2] i1905d reply to 195's search? (TX 0x0008 / 0x0009 around 09:58-10:00) ==")
print(R("grep -a '09:5[89]\\|10:0[0-2]' /var/log/i1905d.log | grep -a 'TX src' | grep -av '0x0004 VENDOR' | head -14; "
        "echo ---all-08-09---; grep -ac '0x0008' /var/log/i1905d.log; grep -ac '0x0009' /var/log/i1905d.log", t=40)[0])

print("\n== [3] 'initialized' set-site strings ==")
I = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh"
for m in ("controller.lua", "core.lua", "main.lua", "node_mngt.lua", "topology.lua", "mesh-utils.lua"):
    out = R("strings -a " + I + "/" + m + " 2>/dev/null | grep -an 'initialized' | head -4", t=40)[0]
    print(m + ":", out.strip() or "(none)")

print("\n== [4] entry-method probes + 60s watch ==")
print("status-init-before:", R("ubus call gl-mesh status 2>/dev/null | grep -a '\"initialized\"' | tr -d ' '", t=30)[0])
for meth in ("refresh_topology", "notify_topology_now", "onbd_scan_status", "trigger_onbd_scan"):
    print(meth, "->", R("timeout 12 ubus call gl-mesh " + meth + " '{}' 2>&1 | head -6", t=30)[0].strip()[:240])
time.sleep(60)
print("status-init-after:", R("ubus call gl-mesh status 2>/dev/null | grep -a '\"initialized\"' | tr -d ' '", t=30)[0])
print("get_topology:", R("ubus call gl-mesh get_topology 2>&1 | head -14", t=40)[0][:500])
print("new gl-mesh lines:", R("tail -12 /var/log/gl-mesh", t=30)[0])

print("\n== [5] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-INITGATE (initialized:true + get_topology = re-fire 195 reset window -> adoption)")
b.close()
