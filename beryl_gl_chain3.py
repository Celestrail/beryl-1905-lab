"""Chain v3: bootstrap files (COMBO path prelude) + setsid persistent launch of i1905d then gl-mesh.
[0] cleanup + baseline
[1] write /opt/mtkmesh/boot_i1905d.lua + boot_glmesh.lua + update launchers
[2] start i1905d, 20s: procs, stdout log, ubus objects
[3] start gl-mesh, 60s: gl-mesh log (did 'wait i1905d ready' clear?), i1905d log
[4] GL ubus: status (onbd_code), get_topology, get_wpslist
[5] crash guard + health
"""
import os, sys, time, re
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
HOST="192.168.8.1"; GLPW=os.environ.get("GLPW","__GLPW__")

def run(c, t=200, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

def push(path, content):
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    std, out, err = c.exec_command("cat > %s" % path, timeout=40)
    std.write(content.encode()); std.flush(); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status(); c.close(); return rc

I = "/opt/mtkmesh/island"; GLUA = I + "/usr/local/lib/lua/5.4"; NAT = "/usr/local/lib/lua/5.4"
LD = "export LD_LIBRARY_PATH=%s/lib:%s/usr/lib:%s/usr/local/lib:/usr/lib" % (I, I, I)
PRE = ('package.cpath="%s/?.so;%s/?/init.so;%s/?.so;%s/?/init.so;"..package.cpath; '
       'package.path="%s/?.lua;%s/?/init.lua;"..package.path; ' % (GLUA, GLUA, NAT, NAT, GLUA, NAT))

print("== [0] cleanup + baseline ==")
print("bad-arg:", run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=40) or "0")
print(run("pkill -f 'mtkmesh/run_' 2>/dev/null; pkill -f 'mtkmesh/boot_' 2>/dev/null; pkill -f 'eco /opt/mtkmesh' 2>/dev/null; pkill -f 'island/usr/sbin' 2>/dev/null; sleep 1; echo cleaned", t=40))

print("\n== [1] boot files + launchers ==")
boot_i19 = PRE + '''print("BOOT-I19 start")
local ok,e = pcall(dofile, "%s/usr/sbin/i1905d")
if ok then print("BOOT-I19 main returned") else print("BOOT-I19 ERR:", tostring(e):sub(1,400)) end
''' % I
boot_gl = PRE + '''print("BOOT-GL start")
local ok,e = pcall(dofile, "%s/usr/sbin/gl-mesh")
if ok then print("BOOT-GL main returned") else print("BOOT-GL ERR:", tostring(e):sub(1,400)) end
''' % I
print("rc i19=%s gl=%s" % (push("/opt/mtkmesh/boot_i1905d.lua", boot_i19), push("/opt/mtkmesh/boot_glmesh.lua", boot_gl)))
LAUNCH_I19 = ("#!/bin/sh\ncd /\n" + LD + "\nexec /usr/bin/eco /opt/mtkmesh/boot_i1905d.lua\n")
LAUNCH_GL = ("#!/bin/sh\ncd /\n" + LD + "\nexec /usr/bin/eco /opt/mtkmesh/boot_glmesh.lua\n")
print("launcher rc:", push("/opt/mtkmesh/run_i1905d.sh", LAUNCH_I19), push("/opt/mtkmesh/run_glmesh.sh", LAUNCH_GL))
print(run("chmod 755 /opt/mtkmesh/run_i1905d.sh /opt/mtkmesh/run_glmesh.sh; echo ok", t=30))

print("\n== [2] start i1905d persistent ==")
print(run("setsid sh /opt/mtkmesh/run_i1905d.sh >/var/log/gl-i1905d.log 2>&1 </dev/null & sleep 20; "
          "echo --procs--; ps | grep -aE 'boot_i1905d|run_i1905d|eco' | grep -av grep | grep -ai 'i1905' | head -4; "
          "echo --stdout-log--; cat /var/log/gl-i1905d.log | tail -30; "
          "echo --i19-uci-log--; tail -10 /var/log/i1905d.log 2>/dev/null || tail -10 /var/log/i1905d 2>/dev/null || echo none; "
          "echo --ubus--; ubus list | grep -ai i1905 || echo no-i1905-object", t=120)[:2600])

print("\n== [3] start gl-mesh persistent ==")
print(run("setsid sh /opt/mtkmesh/run_glmesh.sh >>/var/log/gl-mesh-run.log 2>&1 </dev/null & sleep 60; "
          "echo --procs--; ps | grep -aE 'boot_glmesh|run_glmesh' | grep -av grep | head -3; "
          "echo --runlog--; cat /var/log/gl-mesh-run.log | tail -15; "
          "echo --meshlog--; tail -35 /var/log/gl-mesh", t=200)[:3200])

print("\n== [4] GL ubus readout ==")
st = run("ubus call gl-mesh status 2>&1 | head -100", t=60)
print("status:", (st or "(empty)")[:2600])
print("topology:", run("ubus call gl-mesh get_topology 2>&1 | head -40", t=60)[:1000])
print("wpslist:", run("ubus call gl-mesh get_wpslist 2>&1 | head -20", t=40)[:400])
m = re.search(r'"code"\s*:\s*(\d+)', st or "")
print("ONBD CODE:", m.group(1) if m else "(none yet)")

print("\n== [5] crash guard ==")
now = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=40) or "0"))
print("bad-arg now:", now)
if now > 0:
    print("CRASH LINES -> re-block 195:")
    print(run("nft add table inet gl_195block; nft add chain inet gl_195block filter_input; "
              "nft add chain inet gl_195block filter_fwd; "
              "nft add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop; "
              "nft add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop; "
              "echo 'nft delete table inet gl_195block' > /tmp/_undo195.sh; chmod +x /tmp/_undo195.sh; "
              "nft list tables | grep -a gl_195block", t=60)[:400])
else:
    print("no crashes; 195 stays open")

print("\n== [6] health ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:220])
print("\nDONE-CHAIN3 (both daemons persistent + gl-mesh status JSON = adopt 195)")


