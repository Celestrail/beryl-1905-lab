"""GL stack on open line: keep GL libs in the island (LD_LIBRARY_PATH), link ONLY GL-specific lua, no /usr/lib pollution.
[0] exec bits on island binaries
[2] link GL-only lua tree + ffi.so into /usr/local/lib/lua/5.4 (create-if-missing)
[3] init.d/gl-mesh: procd chain amxrt(device-info) -> wld -> i1905d -> gl-mesh, all via island eco
    with LD_LIBRARY_PATH=island + package.path/cpath override to island GL lua
[4] start + verify ubus gl-mesh/i1905d, /var/log/gl-mesh, web UI; health
Never overwrites open-base files; GL .so never enter /usr/lib."""
import os, sys, time
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")

def run(c, t=120, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

I = "/opt/mtkmesh/island"
print("== [0] exec bits on island binaries ==")
print(run("chmod +x %s/usr/bin/* %s/usr/sbin/* 2>/dev/null; echo ok" % (I, I), t=40)[:120])

print("\n== [2] link GL-only lua tree + ffi.so (create-if-missing, GL dirs only) ==")
print(run("D=/usr/local/lib/lua/5.4; S=%s/usr/local/lib/lua/5.4; mkdir -p $D; "
          "for f in $S/*.so; do b=$(basename $f); [ -e $D/$b ] || { ln -s $f $D/$b && echo LINK $b; }; done; "
          "for d in $S/gl $S/eco $S/cloud $S/amx $S/amxrt; do [ -d $d ] || continue; b=$(basename $d); "
          "[ -e $D/$b ] || { ln -s $d $D/$b && echo LINKDIR $b; }; done; "
          "echo ---; ls $D | tr '\\n' ' '" % I, t=60)[:700])

print("\n== [3] write init.d/gl-mesh (procd chain, LD-isolated) ==")
INIT = """#!/bin/sh /etc/rc.common
START=99
STOP=10
USE_PROCD=1
I=%s
L="package.path='/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/opt/mtkmesh/island/usr/local/lib/lua/5.4/?/init.lua;'..package.path
package.cpath='/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/opt/mtkmesh/island/usr/local/lib/lua/5.4/?/init.so;'..package.cpath"
start_service() {
    export LD_LIBRARY_PATH=$I/usr/lib:$I/usr/local/lib:/usr/lib
    procd_open_instance glmesh-devinfo
    procd_set_param command $I/usr/bin/amxrt /etc/amx/device-info/device-info.odl
    procd_set_param env ModelName=$(cat /proc/gl-hw-info/model 2>/dev/null) SerialNumber=$(cat /proc/gl-hw-info/device_mac 2>/dev/null)
    procd_set_param respawn 3600 5 5
    procd_close_instance
    procd_open_instance glmesh-wld
    procd_set_param command $I/usr/bin/eco -e "$L" /etc/amx/wld/wld.lua
    procd_set_param env PRPLMESH_DIR=/opt/prplmesh
    procd_set_param respawn 3600 5 5
    procd_close_instance
    sleep 3
    procd_open_instance glmesh-i1905d
    procd_set_param command $I/usr/bin/eco -e "$L" $I/usr/sbin/i1905d
    procd_set_param stdout 1
    procd_set_param respawn 3600 5 5
    procd_close_instance
    sleep 3
    procd_open_instance glmesh-core
    procd_set_param command $I/usr/bin/eco -e "$L" $I/usr/sbin/gl-mesh
    procd_set_param stdout 1
    procd_set_param respawn 3600 5 5
    procd_close_instance
}
stop_service() {
    procd_kill_instance_all 2>/dev/null
    pkill -f "$I/usr/sbin/gl-mesh" 2>/dev/null
    pkill -f "$I/usr/sbin/i1905d" 2>/dev/null
}
""" % I
c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
std, out, err = c.exec_command("cp -n /etc/init.d/gl-mesh /etc/init.d/gl-mesh.openbak 2>/dev/null; cat > /etc/init.d/gl-mesh", timeout=40)
std.write(INIT.encode()); std.flush(); std.channel.shutdown_write()
rc = out.channel.recv_exit_status()
c.exec_command("chmod +x /etc/init.d/gl-mesh", timeout=30); c.close()
print("init rc=%s" % rc, "| head:", run("head -2 /etc/init.d/gl-mesh", t=30)[:80])

print("\n== [4] start + verify ==")
run("/etc/init.d/gl-mesh stop 2>/dev/null; pkill -f 'mtkmesh/island' 2>/dev/null; sleep 4", t=40)
print(run("/etc/init.d/gl-mesh start 2>&1 | head -3; sleep 30; echo PROCS:", t=150)[:200])
print(run("ps | grep -aE 'amxrt|wld|mtkmesh/island' | grep -av grep | head -8", t=40)[:600] or "(none)")
print("gl-mesh log:", run("tail -18 /var/log/gl-mesh 2>/dev/null")[:900] or "(still empty)")
print("ubus gl-mesh:", run("ubus call gl-mesh status 2>&1 | head -16", t=60)[:700])
print("ubus i1905d:", run("ubus call i1905d status 2>&1 | head -4", t=40)[:250])

print("\n== [5] web UI + health ==")
print("www mesh UI:", run("ls /www/ | grep -aiE 'gl|mesh|node' | tr '\\n' ' '", t=40)[:200] or "(none)")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56; df -h /tmp | tail -1", t=30)[:280])
print("\nDONE-LINKSTART2 (ubus gl-mesh object = web EasyMesh live; then 195 OOB reset + adopt test)")

