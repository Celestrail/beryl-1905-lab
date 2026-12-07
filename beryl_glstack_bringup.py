"""Bring up GL gl-mesh + i1905d (island) on open line via vendor init, LD-isolated, create-if-missing.
[1] symlink absent MTK paths -> island (never overwrite open-base files)
[2] write /etc/init.d/gl-mesh that sets LD_LIBRARY_PATH=island libs and starts i1905d then gl-mesh (procd respawn)
[3] start; wait; verify ubus gl-mesh object + i1905d iface + /var/log/gl-mesh + web UI files + 195
[4] health (keep calm). No big transfers - all local file ops on Beryl."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def run(c, t=90, retry=2):
    for a in range(retry+1):
        try:
            b=BerylSSH(); rc,o,e=b.run(c,timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a==retry: return "CONNFAIL:"+str(ex)[:50]
            time.sleep(8)

print("== [1] symlink absent MTK paths -> island (create-if-missing) ==")
# list of "dst -> island/src" ; only create dst if absent
links = [
    ("/usr/bin/eco","usr/bin/eco"),
    ("/usr/bin/amxrt","usr/bin/amxrt"),
    ("/usr/bin/amx-cli","usr/bin/amx-cli"),
    ("/usr/sbin/i1905d","usr/sbin/i1905d"),
    ("/usr/sbin/gl-mesh","usr/sbin/gl-mesh"),
    ("/usr/sbin/gl-mesh-old-ip-guard","usr/sbin/gl-mesh-old-ip-guard"),
    ("/usr/local/lib","usr/local/lib"),
    ("/usr/lib/amx","usr/lib/amx"),
    ("/usr/lib/amxrt","usr/lib/amxrt"),
    ("/usr/share/model_images","usr/share/model_images"),
    ("/etc/amx","etc/amx"),
]
cmd = "I=/opt/mtkmesh/island; "
for dst, src in links:
    cmd += "if [ ! -e %s ]; then mkdir -p $(dirname %s); ln -s $I/%s %s && echo \"LINKED %s\"; else echo \"SKIP %s (present)\"; fi; " % (dst,dst,src,dst,dst,dst)
print(run(cmd, t=60)[:600])

print("\n== [2] vendor init.d/gl-mesh (LD-isolated, starts i1905d + gl-mesh via island eco) ==")
INIT = r"""#!/bin/sh /etc/rc.common
START=99
STOP=10
USE_PROCD=1
I=/opt/mtkmesh/island
start_service() {
    export LD_LIBRARY_PATH="$I/usr/lib:$I/usr/local/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    mkdir -p /var/log
    procd_open_instance i1905d
    procd_set_param command "$I/usr/bin/eco" "$I/usr/sbin/i1905d"
    procd_set_param stdout 1
    procd_set_param respawn 3600 5 5
    procd_close_instance
    sleep 3
    procd_open_instance gl-mesh
    procd_set_param command "$I/usr/bin/eco" "$I/usr/sbin/gl-mesh"
    procd_set_param stdout 1
    procd_set_param respawn 3600 5 5
    procd_close_instance
}
stop_service() {
    procd_kill_instance_all 2>/dev/null || { pkill -f "$I/usr/sbin/gl-mesh"; pkill -f "$I/usr/sbin/i1905d"; }
}
"""
# push via stdin (no base64 on box)
import paramiko
c=paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("192.168.8.1", username="root", password=os.environ.get("GLPW","__GLPW__"), port=22, timeout=25, allow_agent=False, look_for_keys=False)
o,c2,e = c.exec_command("cp /etc/init.d/gl-mesh /etc/init.d/gl-mesh.openbak 2>/dev/null; echo backed-up-orig-if-present")
print("init backup:", c2.read().decode(errors='replace').strip())
std,out,err = c.exec_command("cat > /etc/init.d/gl-mesh", timeout=40)
std.write(INIT.encode()); std.flush()
std.channel.shutdown_write()
rc = out.channel.recv_exit_status()
print("wrote /etc/init.d/gl-mesh rc=", rc)
c.close()
print("chmod:", run("chmod +x /etc/init.d/gl-mesh; echo ok", t=30)[:30])

print("\n== [3] start via vendor init + verify ==")
run("pkill -f 'mtkmesh/island/usr/sbin' 2>/dev/null; /etc/init.d/gl-mesh stop 2>/dev/null; sleep 2", t=40)
print(run("/etc/init.d/gl-mesh start 2>&1 | head -4; echo started", t=60)[:200])
time.sleep(20)
print("procs:", run("ps | grep -aE 'mtkmesh/island/usr/sbin' | grep -av grep | head -6")[:400] or "(none)")
print("gl-mesh log:", run("tail -16 /var/log/gl-mesh 2>/dev/null")[:800] or "(still empty)")
print("ubus gl-mesh:", run("ubus call gl-mesh status 2>&1 | head -12", t=60)[:500])
print("ubus i1905d:", run("ubus call i1905d status 2>&1 | head -4", t=40)[:200])
print("nft i1905 tables:", run("nft list tables 2>/dev/null | grep -ai i1905 || nft list table inet i1905 2>/dev/null | head -3", t=40)[:200])

print("\n== [4] GL web UI present? ==")
print(run("ls /www/ 2>/dev/null | grep -aiE 'mesh|gl|node' | tr '\\n' ' '; echo; test -e /www/model_image && echo model_image-present || echo no-model-image", t=40)[:300])

print("\n== [5] health ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56; df -h /tmp | tail -1", t=30)[:280])
print("\nDONE-BRINGUP (if ubus gl-mesh object appears -> GL web EasyMesh UI live on open line; next: 195 OOB reset + adopt)")

