"""Stabilize + locate the REAL patch target.
[1] re-block 195 (nft + boot svc) to stop Agent.Info churn -> let gl-mesh settle
[2] start gl-mesh, confirm UP + crash frozen over 30s
[3] locate the runtime './files/common/mesh_core.lua' + './files/mesh_shared/broker.lua'
    (cwd-relative; find where they physically live on disk / get deployed from)
[4] determine the actual load path for require('gl.mesh.core'): does gl-mesh set
    package.path to './files/?'; is the package core.lua even in that path?
[5] check if the runtime files are bytecode or text (patchable) and which opkg ships them"""
import os, sys, time
sys.path.insert(0, os.getcwd())
import paramiko

HOST, USER, GLPW = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__")
def connect():
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    return c
def run(c, cmd, t=90):
    ch=c.get_transport().open_session(); ch.settimeout(t); ch.exec_command(cmd)
    out=b""
    while True:
        d=ch.recv(1<<20)
        if d: out+=d
        elif ch.exit_status_ready(): break
    return out.decode(errors="replace")

REBLOCK = ("nft add table inet gl_195block 2>/dev/null; "
 "nft add chain inet gl_195block filter_input '{ type filter hook input  priority filter; }' 2>/dev/null; "
 "nft add rule  inet gl_195block filter_input  'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; "
 "nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; "
 "nft add rule  inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; "
 "/etc/init.d/gl195block start 2>/dev/null; echo re-blocked")

print("== [1] re-block 195 ==")
c=connect()
print(run(c, REBLOCK, 40).strip())
print("block live:", run(c, "nft list ruleset 2>/dev/null | grep -ac 'e0:1f:2b'", 40).strip())
print("stop+start gl-mesh:", run(c, "/etc/init.d/gl-mesh stop 2>&1|head -2; sleep 2; /etc/init.d/gl-mesh start 2>&1|head -2", 120).strip())
c.close()

print("\n== [2] stability ==")
for i in range(4):
    time.sleep(10)
    c=connect()
    out=run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
               "PROCD=$(logread -e gl-mesh 2>/dev/null | grep -ac 'crash loop')", 40)
    c.close()
    print("   +%ds: %s" % (10*(i+1), out.strip()))

print("\n== [3] locate runtime files ==")
c=connect()
# cwd of gl-mesh when it was running was '/'; so ./files = /files
print("ls /files/:", run(c, "ls -la /files/ 2>/dev/null | head; echo ---; ls -la /files/common/ /files/mesh_shared/ 2>/dev/null | head -40", 40))
# find on-disk copies of these names anywhere
print("find mesh_core.lua / broker.lua anywhere:", run(c, "find / -xdev -path /proc -prune -o \\( -name 'mesh_core.lua' -o -name 'broker.lua' \\) -print 2>/dev/null", 60))
# where does the opkg deploy files/? look at gl-sdk5-mesh .list
print("gl-sdk5-mesh file list (files/ entries):", run(c, "grep -aE 'files/(common|mesh_shared)/(mesh_core|broker)\\.lua' /usr/lib/opkg/info/gl-sdk5-mesh.list 2>/dev/null | head", 40))
# maybe under /usr/sbin/gl-mesh/ subdir (the './files' relative to a subdir)
print("subdir near /usr/sbin/gl-mesh:", run(c, "ls -la /usr/sbin/ | grep -i mesh; find /usr/sbin /usr/lib -xdev -path '*files/mesh_shared/broker.lua' 2>/dev/null | head", 40))
c.close()

print("\n== [4] how does gl-mesh load gl.mesh.core? (package.path + dofile) ==")
c=connect()
# the entry is bytecode; read its strings for path/dofile/setup
print("entry strings (path/dofile/core):", run(c, "strings /usr/sbin/gl-mesh 2>/dev/null | grep -iE 'files/|dofile|package.path|core|\\.lua' | head -20", 40))
# is there a launcher shell around /usr/sbin/gl-mesh that sets cwd + LUA_PATH?
print("procd command (from init.d):", run(c, "grep -a 'procd_set_param command' /etc/init.d/gl-mesh", 40))
# check if a plain-text launcher exists
print("any text launcher:", run(c, "file /usr/sbin/gl-mesh 2>/dev/null; head -c 100 /usr/sbin/gl-mesh | xxd | head -2", 40))
c.close()

print("\n== [5] bytecode-or-text of the runtime files + owning pkg ==")
c=connect()
for f in ["/files/common/mesh_core.lua", "/files/mesh_shared/broker.lua",
          "/usr/local/lib/lua/5.4/gl/mesh/core.lua"]:
    h = run(c, "xxd -l 8 %s 2>/dev/null" % f, 40).strip()
    print("  %-44s %s" % (f, h[:40] or "(absent)"))
print("opkg owning files/:", run(c, "grep -rlsE '/files/(common|mesh_shared)' /usr/lib/opkg/info/*.list 2>/dev/null | head; grep -iE '^Package:' /usr/lib/opkg/info/gl-sdk5-mesh.control 2>/dev/null", 40))
c.close()
print("DONE")


