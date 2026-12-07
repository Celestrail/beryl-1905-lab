"""GL stack on open line via WRAPPER scripts (robust: Lua prelude in a file, no arg-tokenizing).
[0] exec bits on island usr/bin + usr/sbin
[1] link island GL-only lua tree into /usr/local/lib/lua/5.4 (create-if-missing, GL dirs only)
[2] write 3 wrapper .sh (LD_LIBRARY_PATH + eco -e prelude -> island i1905d/gl-mesh/wld)
[3] new /etc/init.d/gl-mesh (procd: device-info amxrt -> wld -> i1905d -> gl-mesh, all via wrappers)
[4] start + verify: procs, /var/log/gl-mesh, ubus gl-mesh + i1905d objects, GL web UI
[5] health. No /usr/lib pollution; GL libs stay in island."""
import os, sys, time
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")

def run(c, t=150, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

I = "/opt/mtkmesh/island"
GLUA = I + "/usr/local/lib/lua/5.4"
ECO = I + "/usr/bin/eco"

print("== [0] exec bits on island binaries ==")
print(run("chmod +x %s/usr/bin/* %s/usr/sbin/* 2>/dev/null; echo ok; ls -la %s/usr/bin/eco" % (I, I, I), t=40)[:160])

print("\n== [1] link GL-only lua tree into Beryl lua path (create-if-missing) ==")
print(run("D=/usr/local/lib/lua/5.4; S=%s; mkdir -p $D; for f in $S/*.so; do b=$(basename $f); "
          "[ -e $D/$b ] || { ln -s $f $D/$b && echo LINK $b; }; done; "
          "for d in $S/gl $S/eco $S/cloud $S/amx $S/amxrt; do [ -d $d ] || continue; b=$(basename $d); "
          "[ -e $D/$b ] || { ln -s $d $D/$b && echo LINKDIR $b; }; done; echo done" % GLUA, t=60)[:500])

# ---- push wrapper + init via stdin (no base64 on box) ----
WRAP = {
 "run-i1905d.sh": "#!/bin/sh\nexport LD_LIBRARY_PATH=%s/usr/lib:%s/usr/local/lib:/usr/lib\n"
                  "PRE='package.path=\"%s/?.lua;%s/?/init.lua;\"..package.path; package.cpath=\"%s/?.so;\"..package.cpath'\n"
                  "exec %s -e \"$PRE\" %s/usr/sbin/i1905d\n" % (I, I, GLUA, GLUA, GLUA, ECO, I),
 "run-glmesh.sh": "#!/bin/sh\nexport LD_LIBRARY_PATH=%s/usr/lib:%s/usr/local/lib:/usr/lib\n"
                  "PRE='package.path=\"%s/?.lua;%s/?/init.lua;\"..package.path; package.cpath=\"%s/?.so;\"..package.cpath'\n"
                  "exec %s -e \"$PRE\" %s/usr/sbin/gl-mesh\n" % (I, I, GLUA, GLUA, GLUA, ECO, I),
 "run-wld.sh":    "#!/bin/sh\nexport LD_LIBRARY_PATH=%s/usr/lib:%s/usr/local/lib:/usr/lib\n"
                  "PRE='package.path=\"%s/?.lua;%s/?/init.lua;\"..package.path; package.cpath=\"%s/?.so;\"..package.cpath'\n"
                  "exec %s -e \"$PRE\" /etc/amx/wld/wld.lua\n" % (I, I, GLUA, GLUA, GLUA, ECO),
 "run-devinfo.sh":"#!/bin/sh\nexport LD_LIBRARY_PATH=%s/usr/lib:%s/usr/local/lib:/usr/lib\n"
                  "exec %s/usr/bin/amxrt /etc/amx/device-info/device-info.odl\n" % (I, I, I),
}
INIT = """#!/bin/sh /etc/rc.common
START=99
STOP=10
USE_PROCD=1
W=/opt/mtkmesh
start_service() {
    procd_open_instance gl-devinfo
    procd_set_param command $W/run-devinfo.sh
    procd_set_param env ModelName=$(cat /proc/gl-hw-info/model 2>/dev/null) SerialNumber=$(cat /proc/gl-hw-info/device_mac 2>/dev/null)
    procd_set_param respawn 3600 5 5
    procd_close_instance
    sleep 3
    procd_open_instance gl-wld
    procd_set_param command $W/run-wld.sh
    procd_set_param env PRPLMESH_DIR=/opt/prplmesh
    procd_set_param respawn 3600 5 5
    procd_close_instance
    sleep 3
    procd_open_instance gl-i1905d
    procd_set_param command $W/run-i1905d.sh
    procd_set_param stdout 1
    procd_set_param respawn 3600 5 5
    procd_close_instance
    sleep 4
    procd_open_instance gl-core
    procd_set_param command $W/run-glmesh.sh
    procd_set_param stdout 1
    procd_set_param respawn 3600 5 5
    procd_close_instance
}
stop_service() {
    procd_kill_instance_all 2>/dev/null
    pkill -f 'mtkmesh/island/usr/sbin' 2>/dev/null
}
"""
def push(path, content):
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    std, out, err = c.exec_command("cat > %s" % path, timeout=40)
    std.write(content.encode()); std.flush(); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status()
    c.exec_command("chmod +x %s" % path, timeout=20)
    c.close(); return rc

print("\n== [2] write wrappers ==")
for name, content in WRAP.items():
    print("  %s rc=%s" % (name, push("/opt/mtkmesh/" + name, content)))
print("== [3] write init ==")
print("  init rc=%s | head: %s" % (push("/etc/init.d/gl-mesh", INIT), run("head -2 /etc/init.d/gl-mesh", t=30)[:60]))

print("\n== [4] start + verify ==")
run("/etc/init.d/gl-mesh stop 2>/dev/null; pkill -f 'mtkmesh/island' 2>/dev/null; pkill -f 'mtkmesh/run-' 2>/dev/null; sleep 4", t=40)
print(run("/etc/init.d/gl-mesh start 2>&1 | head -3; sleep 35; echo PROCS:", t=150)[:160])
print(run("ps | grep -aE 'mtkmesh/(run-|island)' | grep -av grep | head -10", t=40)[:600] or "(none)")
print("gl-mesh log:", run("tail -18 /var/log/gl-mesh 2>/dev/null")[:900] or "(still empty)")
print("ubus gl-mesh:", run("ubus call gl-mesh status 2>&1 | head -16", t=60)[:700])
print("ubus i1905d:", run("ubus call i1905d status 2>&1 | head -4", t=40)[:220])

print("\n== [5] web UI + health ==")
print("www:", run("ls /www/ | grep -aiE 'gl_|mesh|node|glhome' | tr '\\n' ' ' | head -c 200", t=40) or "(none)")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56; df -h /tmp | tail -1", t=30)[:280])
print("\nDONE-WRAPPER (ubus gl-mesh object = GL EasyMesh live on open line; next: 195 OOB reset + adopt)")

