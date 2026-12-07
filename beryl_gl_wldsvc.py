"""WLD via the ISLAND's OWN launcher (never read it!): island/bin + island/sbin inventory, fix LD, restart devinfo+wld,
verify X_PRPLWARE objects appear on ubus, gl-mesh subs stop, initialized/topology.
[0] process-time snapshot (who's the load-12 spinner?)
[1] island original run-*.sh + amx daemon inventory (bin/, sbin/)
[2] build fixed /opt/mtkmesh/run-devinfo.sh + run-wld.sh FROM THE ISLAND'S INVOCATION + FULL LD
[3] restart devinfo (12s) + wld (30s): logs + ubus X_PRPLWARE objects
[4] single gl-mesh restart: subscription-error delta, initialized, get_topology, onbd
[5] crash guard + health (195 stays blocked)"""
import os, sys, time, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
I = "/opt/mtkmesh/island"
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")
FULLLD = f"{I}/lib:{I}/usr/lib:{I}/usr/local/lib:/usr/lib"

def run(c, t=150, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(6)

def cat(path, content):
    import paramiko
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    std, out, err = c.exec_command("cat > %s" % path, timeout=40)
    std.write(content.encode()); std.flush(); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status(); c.close(); return rc

print("== [0] who's the spinner? (per-proc TIME) ==")
print(run("ps -o pid,time,args | grep -aE 'eco|amxrt|gl-mesh|i1905d' | grep -av grep | head -20", t=40)[:1400])
print("load:", run("cat /proc/loadavg", t=20)[:60])

print("\n== [1] island original launchers + amx daemons ==")
print("island bin/:", run("ls -la %s/bin/ 2>/dev/null | head -30" % I, t=30)[:800])
print("island sbin/:", run("ls -la %s/sbin/ 2>/dev/null | head -30", t=30)[:800])
print("island run-*.sh contents:",
      run("for f in $(find %s -maxdepth 3 -name 'run-*' 2>/dev/null); do echo \"=== $f\"; cat $f; done | head -80" % I, t=40)[:2600])
print("island init.d/gl-mesh full:", run("cat %s/etc/init.d/gl-mesh 2>/dev/null | head -60" % I, t=30)[:1600])

print("\n== [2] fixed launchers: island invocation + FULL LD ==")
# Island's gl-mesh init.d: gl-devinfo -> $W/run-devinfo.sh (amxrt device-info.odl); gl-wld -> $W/run-wld.sh (PRPLMESH_DIR)
LA_DEV = f"""#!/bin/sh
cd /
export PATH=/opt/mtkmesh/bin:$PATH
export LD_LIBRARY_PATH={FULLLD}
export ModelName=$(cat /proc/gl-hw-info/model 2>/dev/null) SerialNumber=$(cat /proc/gl-hw-info/device_mac 2>/dev/null)
exec {I}/usr/bin/amxrt /etc/amx/device-info/device-info.odl
"""
LA_WLD = f"""#!/bin/sh
cd /
export PATH=/opt/mtkmesh/bin:$PATH
export LD_LIBRARY_PATH={FULLLD}
export PRPLMESH_DIR=/opt/prplmesh
exec {I}/usr/bin/amxrt /etc/amx/wld/wld.odl
"""
print("rewrote devinfo rc=%s wld rc=%s (amxrt wld.odl form; island may specify lua variant -> check [3] logs, adjust if it fails)" % (cat("/opt/mtkmesh/run-devinfo.sh", LA_DEV), cat("/opt/mtkmesh/run-wld.sh", LA_WLD)))
print(run("chmod 755 /opt/mtkmesh/run-devinfo.sh /opt/mtkmesh/run-wld.sh", t=20)[:80])

print("\n== [3] restart devinfo + wld (amxrt form) ==")
print(run("for p in $(ps | grep -aE 'run-devinfo|run-wld|amxrt' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done; sleep 2; "
          "setsid sh /opt/mtkmesh/run-devinfo.sh >/var/log/gl-devinfo.log 2>&1 </dev/null & sleep 12; "
          "echo --devinfo--; ps -o pid,args | grep -a 'amxrt' | grep -av grep | head -3 || echo DEAD; tail -8 /var/log/gl-devinfo.log", t=90)[:900])
print(run("setsid sh /opt/mtkmesh/run-wld.sh >/var/log/gl-wld.log 2>&1 </dev/null & sleep 30; "
          "echo --wld--; ps -o pid,args | grep -aE 'amxrt.*wld|/etc/amx/wld' | grep -av grep | head -3 || echo DEAD; "
          "tail -15 /var/log/gl-wld.log", t=120)[:1200])
print("ubus objects now:", run("ubus list 2>/dev/null | tr '\\n' ' ' | grep -aoE '(X_PRPLWARE-[A-Za-z._-]+|device_info[A-Za-z._-]*|[a-z-]*device-info[a-z.-]*)' | sort -u | head -25; "
      "echo; echo count-prplware=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE')", t=60)[:700])

print("\n== [4] single gl-mesh restart; subscription delta ==")
print(run("for p in $(ps | grep -a 'boot_glmesh' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done; sleep 2; "
          "setsid sh /opt/mtkmesh/run_glmesh.sh >/var/log/gl-mesh-run.log 2>&1 </dev/null & sleep 45; "
          "echo --gl--; ps | grep -a 'boot_glmesh' | grep -av grep | head -2 || echo DEAD; "
          "echo --new-window-sub-errs--; tail -250 /var/log/gl-mesh | grep -ac 'subscription activation failed'; "
          "echo --non-sub-errors--; tail -250 /var/log/gl-mesh | grep -av 'subscription activation' | grep -aiE 'err' | tail -10; "
          "tail -8 /var/log/gl-mesh", t=180)[:2400])
st = run("ubus call gl-mesh status 2>&1 | head -50", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
print("initialized:", ini.group(1) if ini else "?")
print("get_topology:", run("ubus call gl-mesh get_topology 2>&1 | head -25", t=60)[:800])

print("\n== [5] crash guard + health ==")
print("bad-arg:", run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0",
      "| gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=30)[:50])
print("load:", run("cat /proc/loadavg", t=20)[:60], "| eco/amxrt:", run("ps | grep -acE 'eco|amxrt' | head -1", t=20)[:10])
print("\nDONE-WLDSVC (wld.odl via amxrt -> X_PRPLWARE objects -> subs stop -> initialized:true = JOIN WINDOW; else log names next gap)")

