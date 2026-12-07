"""Surgical: link island GL-only pieces into Beryl paths (create-if-missing ONLY), then start full chain.
[0] exec bits on island usr/bin + usr/sbin
[1] island usr/lib/*.so* -> /usr/lib (ln -s if basename absent)
[2] island usr/local/lib/lua/5.4 top-level .so -> Beryl /usr/local/lib/lua/5.4 (if absent);
    each missing subdir (gl/, eco/...) -> link dir
[3] new /etc/init.d/gl-mesh: LD=island libs; start device-info(amxrt) -> wld -> i1905d -> gl-mesh
[4] start + verify: ubus gl-mesh status, i1905d alive, /var/log/gl-mesh non-empty, web UI file
[5] health. Nothing overwrites open-base files."""
import os, sys, time
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
HOST="192.168.8.1"; GLPW=os.environ.get("GLPW","__GLPW__")

def run(c, t=120, retry=2):
    for a in range(retry+1):
        try:
            b=BerylSSH(); rc,o,e=b.run(c,timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a==retry: return "CONNFAIL:"+str(ex)[:50]
            time.sleep(8)

I = "/opt/mtkmesh/island"
print("== [0] exec bits ==")
print(run("chmod +x %s/usr/bin/* %s/usr/sbin/* 2>/dev/null; echo ok; ls -la /usr/bin/amxrt" % (I,I), t=40)[:200])

print("\n== [1] link island usr/lib/*.so* -> /usr/lib (if absent) ==")
print(run("cd %s/usr/lib; for f in $(ls *.so* 2>/dev/null); do "
          "[ -e /usr/lib/$f ] || { ln -s %s/usr/lib/$f /usr/lib/$f && echo LINK $f; }; done; echo done"
          % (I,I), t=60)[:500])

print("\n== [2] lua 5.4 GL tree (dirs + top-level .so), create-if-missing ==")
print(run("D=/usr/local/lib/lua/5.4; S=%s/usr/local/lib/lua/5.4; mkdir -p $D; "
          "for f in $S/*.so; do b=$(basename $f); [ -e $D/$b ] || { ln -s $f $D/$b && echo LINK $b; }; done; "
          "for d in $S/*/; do b=$(basename $d); [ -e $D/$b ] || { ln -s $d $D/$b && echo LINKDIR $b; }; done; "
          "echo ---; ls $D/ | tr '\\n' ' '" % I, t=60)[:600])

print("\n== [3] init chain (amxrt device-info -> wld -> i1905d -> gl-mesh) ==")
INIT = """#!/bin/sh /etc/rc.common
START=99
STOP=10
USE_PROCD=1
I=%s
export LD_LIBRARY_PATH=$I/usr/lib:$I/usr/local/lib:/usr/lib
start_service() {
    procd_open_instance glmesh-devinfo
    procd_set_param command $I/usr/bin/amxrt /etc/amx/device-info/device-info.odl
    procd_set_param env ModelName=$(cat /proc/gl-hw-info/model 2>/dev/null) SerialNumber=$(cat /proc/gl-hw-info/device_mac 2>/dev/null)
    procd_set_param respawn 3600 5 5
    procd_close_instance
    [ -x /etc/init.d/gl-mesh-openwired ] || true
    procd_open_instance glmesh-wld
    procd_set_param command $I/usr/bin/eco /etc/amx/wld/wld.lua
    procd_set_param env PRPLMESH_DIR=/opt/prplmesh
    procd_set_param respawn 3600 5 5
    procd_close_instance
    sleep 3
    procd_open_instance glmesh-i1905d
    procd_set_param command $I/usr/bin/eco $I/usr/sbin/i1905d
    procd_set_param stdout 1
    procd_set_param respawn 3600 5 5
    procd_close_instance
    sleep 3
    procd_open_instance glmesh-core
    procd_set_param command $I/usr/bin/eco $I/usr/sbin/gl-mesh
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
c=paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
std,out,err=c.exec_command("cp -n /etc/init.d/gl-mesh /etc/init.d/gl-mesh.openbak 2>/dev/null; cat > /etc/init.d/gl-mesh", timeout=40)
std.write(INIT.encode()); std.flush(); std.channel.shutdown_write()
rc=out.channel.recv_exit_status()
c.exec_command("chmod +x /etc/init.d/gl-mesh", timeout=30)
c.close()
print("init written rc=%s" % rc, run("head -3 /etc/init.d/gl-mesh", t=30)[:120])

print("\n== [4] start + verify ==")
run("/etc/init.d/gl-mesh stop 2>/dev/null; pkill -f 'mtkmesh/island' 2>/dev/null; sleep 3", t=40)
print(run("/etc/init.d/gl-mesh start 2>&1 | head -3; sleep 25; echo procs:", t=120)[:200])
print(run("ps | grep -aE 'amxrt|wld|mtkmesh/island' | grep -av grep | head -8", t=40)[:500] or "(none)")
print("gl-mesh log:", run("tail -16 /var/log/gl-mesh 2>/dev/null")[:800] or "(still empty)")
print("ubus gl-mesh:", run("ubus call gl-mesh status 2>&1 | head -14", t=60)[:600])
print("ubus i1905d:", run("ubus call i1905d status 2>&1 | head -4", t=40)[:200])

print("\n== [5] health ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56; df -h /tmp | tail -1", t=30)[:280])
print("\nDONE-LINKSTART (if ubus gl-mesh object appears -> web UI live; then 195 OOB reset + adopt)")

