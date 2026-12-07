"""Chain bring-up: persistent i1905d + gl-mesh via native eco (island entries, LD-isolated), then GL ubus readout.
[0] baseline crash counter + ubus objects
[1] i1905d entry introspection (why did it return clean standalone?)
[2] launcher scripts /opt/mtkmesh/run_i1905d.sh + run_glmesh.sh
[3] start i1905d (nohup) -> 15s -> alive? ubus i1905d object? log tail
[4] start gl-mesh (nohup) -> 55s -> ubus gl-mesh status (onbd_code! nodes! wps!), get_topology, log tails
[5] crash-delta guard: re-block 195 (nft gl_195block) only if bad-arg count moved
[6] health"""
import os, sys, time, re
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
HOST="192.168.8.1"; GLPW=os.environ.get("GLPW","__GLPW__")

def run(c, t=150, retry=2):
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

I = "/opt/mtkmesh/island"
LD = "export LD_LIBRARY_PATH=%s/lib:%s/usr/lib:%s/usr/local/lib:/usr/lib" % (I, I, I)

print("== [0] baseline ==")
base = run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null || echo 0", t=40)
print("bad-arg baseline:", base)
print("ubus objects now:", run("ubus list 2>/dev/null | tr '\\n' ' ' | head -c 500", t=40))
# kill any leftovers from earlier tests
print("cleanup:", run("pkill -f 'mtkmesh/island/usr/sbin' 2>/dev/null; pkill -f '_full2.lua' 2>/dev/null; sleep 1; echo done", t=40))

print("\n== [1] i1905d entry introspection ==")
print("entry type:", run("file %s/usr/sbin/i1905d 2>/dev/null | head -1; head -c 400 %s/usr/sbin/i1905d | tr '\\n' ' ' | head -c 400" % (I, I), t=40)[:500])
print(run("grep -anE 'os.exit|exit|enabled|enabled' %s/usr/sbin/i1905d | head -12" % I, t=40)[:500] or "(no exit/guard lines in entry)")
print("gl.i1905d module head:", run("head -30 %s/usr/local/lib/lua/5.4/gl/i1905d.lua 2>/dev/null || head -30 %s/usr/local/lib/lua/5.4/gl/mesh/i1905.lua 2>/dev/null" % (I, I), t=40)[:800])

print("\n== [2] launcher scripts ==")
LAUNCH_I19 = """#!/bin/sh
cd /
export LD_LIBRARY_PATH=/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib
exec /usr/bin/eco /opt/mtkmesh/island/usr/sbin/i1905d
"""
LAUNCH_GL = """#!/bin/sh
cd /
export LD_LIBRARY_PATH=/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib
exec /usr/bin/eco /opt/mtkmesh/island/usr/sbin/gl-mesh
"""
print("rc i19=%s rc gl=%s" % (push("/opt/mtkmesh/run_i1905d.sh", LAUNCH_I19), push("/opt/mtkmesh/run_glmesh.sh", LAUNCH_GL)))
print(run("chmod 755 /opt/mtkmesh/run_i1905d.sh /opt/mtkmesh/run_glmesh.sh; ls -la /opt/mtkmesh/*.sh", t=40)[:300])

print("\n== [3] start i1905d (persistent) ==")
print(run("nohup sh /opt/mtkmesh/run_i1905d.sh >/var/log/gl-i1905d.log 2>&1 & echo launched pid=$!; sleep 15; "
          "ps | grep -a 'i1905d' | grep -av grep | head -3; echo --ubus--; ubus list | grep -ai 'i1905' || echo no-i1905-ubus-object; "
          "echo --log--; tail -20 /var/log/gl-i1905d.log; echo --glmeshlog--; tail -6 /var/log/gl-mesh 2>/dev/null", t=90)[:1500])

print("\n== [4] start gl-mesh (persistent) ==")
print(run("nohup sh /opt/mtkmesh/run_glmesh.sh >>/var/log/gl-mesh-run.log 2>&1 & echo launched pid=$!; sleep 55; "
          "ps | grep -aE 'mtkmesh/run' | grep -av grep | head -4; echo --i19log--; tail -15 /var/log/gl-i1905d.log; "
          "echo --meshlog--; tail -25 /var/log/gl-mesh; echo --runlog--; tail -10 /var/log/gl-mesh-run.log 2>/dev/null", t=150)[:2500])

print("\n== [4b] GL ubus readout ==")
print("status:", run("ubus call gl-mesh status 2>&1 | head -60", t=60)[:2000])
print("topology:", run("ubus call gl-mesh get_topology 2>&1 | head -30", t=60)[:800])
print("wpslist:", run("ubus call gl-mesh get_wpslist '{\"sid\":\"1\"}' 2>&1 | head -20", t=40)[:400])

print("\n== [5] crash guard ==")
now = run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null || echo 0", t=40)
print("bad-arg now:", now, "(baseline %s)" % base)
if re.sub(r'\D', '', str(now)) != re.sub(r'\D', '', str(base)) and int(re.sub(r'\D', '', str(now))) > 0:
    print("CRASH LOOP MOVED -> re-blocking 195 L2:")
    print(run("nft add table inet gl_195block; nft add chain inet gl_195block filter_input; nft add chain inet gl_195block filter_fwd; "
              "nft add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop; "
              "nft add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop; "
              "echo 'nft delete table inet gl_195block' > /tmp/_undo195.sh; chmod +x /tmp/_undo195.sh; nft list table inet gl_195block | head -20", t=60)[:700])
else:
    print("no crash movement; 195 stays open")

print("\n== [6] health ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56; ps | grep -ac 'eco'", t=30)[:220])
print("\nDONE-CHAIN (i1905d ubus object + gl-mesh 'status' JSON w/ onbd_code = 195 adopt window: unblock, PBC or SEARCH, watch add nodes)")


