"""Register the missing X_PRPLWARE-COM_* AMX objects (prplware COM ODL host) + revive WLD against a live AMX runtime.
READ-dominant; only start documented open-base services; no radio reload; 195 stays L2-blocked.
[0] dedupe (amx-cli orphans; single i1905d/wld/glmesh/amxrt)
[1] grep who DEFINES X_PRPLWARE-COM_WiFiController / COM_Agent (island ODLs? /opt/prplmesh ODLs? /etc/amx?)
[2] AMX runtime state: amxrt procs, /var/run + /tmp amx sockets; how wld.lua's lamx finds the runtime (strings/env)
[3] WLD revive: ensure amxrt alive -> foreground wld.lua 20s (real output); if still 'connect AMX runtime': 
    try 'amxrt /etc/amx/wld/wld.odl' foreground (mod-dmext.so now present) -> ODL hosting under amxrt
[4] COM objects: if /opt/prplmesh ODLs define X_PRPLWARE-COM_*, host them (amxrt on those ODL dirs or open-base service)
[5] ubus: X_PRPLWARE-COM count + WiFi count
[6] gl-mesh restart 45s: subscription success? initialized? get_topology? onbd_code?
[7] i1905d alive + 0x0004 TX; crash guard; health
TRIM-LEDGER += (any new amxrt ODL hosts started)"""
import os, sys, time, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
I = "/opt/mtkmesh/island"
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")
FULLLD = I + "/lib:" + I + "/usr/lib:" + I + "/usr/local/lib:/usr/lib"

def run(c, t=200, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(6)

print("== [0] dedupe ==")
print(run("n=0; for p in $(ps | grep -a 'amx-cli' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; n=$((n+1)); done; echo amx-cli-killed=$n; "
          "for p in $(ps | grep -aE 'boot_i1905d|boot_glmesh|boot_wld' | grep -av grep | awk '{print $1}' | tail -n +2); do kill -9 $p 2>/dev/null; done; "
          "amxtmp=$(ps | grep -a 'island/usr/bin/amxrt' | grep -av grep | awk '{print $1}' | head -1); "
          "for p in $(ps | grep -a 'island/usr/bin/amxrt' | grep -av grep | awk '{print $1}'); do [ \"$p\" != \"$amxtmp\" ] && kill -9 $p 2>/dev/null; done; "
          "sleep 2; echo keep-amxrt=$amxtmp; echo i19=$(ps|grep -ac 'boot_i1905d') gl=$(ps|grep -ac 'boot_glmesh') wld=$(ps|grep -ac 'boot_wld')", t=90)[:500])

print("\n== [1] who DEFINES the X_PRPLWARE-COM objects? ==")
print(run("grep -rla 'X_PRPLWARE-COM_WiFiController' /opt/prplmesh /etc/amx " + I + "/opt/prplmesh " + I + "/etc/amx 2>/dev/null | head -10; "
          "echo --agent-com--; grep -rla 'X_PRPLWARE-COM_Agent' /opt/prplmesh /etc/amx " + I + "/opt/prplmesh 2>/dev/null | head -6; "
          "echo --odl-trees--; ls /opt/prplmesh/config/agent/ /opt/prplmesh/config/controller/ 2>/dev/null | head -12; "
          "ls /opt/prplmesh/config/agent/odl /opt/prplmesh/config/controller/odl 2>/dev/null | head -12", t=90)[:1400])
print("prplware daemons present on open base:", run("ls -la /opt/prplmesh/bin/ 2>/dev/null | head -12; echo --init--; ls /etc/init.d/ | grep -ai prpl", t=40)[:500])

print("\n== [2] AMX runtime state (sockets + how lamx finds it) ==")
print("amxrt procs:", run("ps | grep -a 'amxrt' | grep -av grep | head -4 || echo NO-AMXRT", t=30)[:400])
print("amx sockets:", run("ls -la /var/run/ | grep -ai amx; ls /tmp/ | grep -ai amx; cat /proc/net/unix | grep -aiE 'amx' | head -6 || echo none", t=40)[:500])
print("amxrt env/socket strings:", run("strings " + I + "/usr/bin/amxrt | grep -aiE 'amx_server|/var/run/amx|/tmp/amx|amx.sock|AMX_|amxb|uri|ubus' | sort -u | head -20", t=40)[:900])
print("wld.lua amx-connect strings:", run("strings /etc/amx/wld/wld.lua | grep -aiE 'amx|connect|runtime|ubus|lamx' | sort -u | head -15", t=40)[:700])

print("\n== [3] WLD revive ==")
print("ensure amxrt (devinfo host) alive:", run("ps | grep -a 'amxrt /etc/amx/device-info' | grep -av grep | head -1 || { setsid sh /opt/mtkmesh/run-devinfo.sh >/var/log/gl-devinfo.log 2>&1 </dev/null & sleep 8; ps | grep -a 'amxrt' | grep -av grep | head -2; }; echo amxrt-now=$(ps|grep -ac amxrt)", t=60)[:500])
print("foreground wld.lua 20s (real output):", run("cd /; export LD_LIBRARY_PATH=%s; export PRPLMESH_DIR=/opt/prplmesh; "
      "(timeout 20 %s/usr/bin/eco /etc/amx/wld/wld.lua >/tmp/_wldfg.out 2>&1; echo WLD-RC=$? >/tmp/_wldfg.rc); cat /tmp/_wldfg.rc; head -20 /tmp/_wldfg.out"
      % (FULLLD, I), t=90)[:1400])
print("fallback: amxrt wld.odl 12s (mod-dmext now present):", run("cd /; export LD_LIBRARY_PATH=%s; "
      "(timeout 12 %s/usr/bin/amxrt /etc/amx/wld/wld.odl >/tmp/_wldamx2.out 2>&1; echo AMXWLD-RC=$? >/tmp/_wldamx2.rc); cat /tmp/_wldamx2.rc; head -15 /tmp/_wldamx2.out"
      % (FULLLD, I), t=60)[:900])

print("\n== [4] host the COM ODLs (if defined by prplmesh ODLs) ==")
print(run("odl=$(grep -rla 'X_PRPLWARE-COM_WiFiController' /opt/prplmesh/config /opt/prplmesh/share 2>/dev/null | head -1); echo com-odl=$odl; "
          "if [ -n \"$odl\" ]; then d=$(dirname $odl); echo hosting-dir=$d; fi", t=40)[:400])
# If open-base prplmesh service exists, it's the documented host: check enabled + processes (do NOT start radios yet)
print("open-base prplmesh service:", run("grep -aE 'beerocks|amxrt|odl' /etc/init.d/prplmesh 2>/dev/null | head -12; "
      "echo --procs--; ps | grep -aE 'beerocks_controller|beerocks_agent' | grep -av grep | head -4 || echo NOT-RUNNING", t=40)[:700])

print("\n== [5] ubus COM + WiFi counts ==")
print(run("echo xprpl=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE'); echo wifi=$(ubus list 2>/dev/null | grep -ac '^WiFi'); "
          "ubus list 2>/dev/null | grep -aiE 'X_PRPLWARE|COM_' | head -8", t=40)[:400])

print("\n== [6] gl-mesh restart 45s ==")
print(run("setsid sh /opt/mtkmesh/run_glmesh.sh >/var/log/gl-mesh-run.log 2>&1 </dev/null & sleep 45; "
          "echo --ps--; ps | grep -a 'boot_glmesh' | grep -av grep | head -2 || echo GL-DEAD; "
          "echo --last--; tail -14 /var/log/gl-mesh", t=180)[:1600])
st = run("ubus call gl-mesh status 2>&1 | head -50", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
cod = re.search(r'"code"\s*:\s*"(\d+)"', st or "")
print("initialized:", ini.group(1) if ini else "(?)", "| onbd code:", cod.group(1) if cod else "(none)")
print("get_topology:", run("ubus call gl-mesh get_topology 2>&1 | head -25", t=60)[:700])

print("\n== [7] i1905d + crash guard + health ==")
print("i1905d:", run("ps | grep -a 'boot_i1905d' | grep -av grep | head -1 || echo DEAD", t=20)[:120],
      "| 0x0004-TX:", run("grep -ac 'type: 0x0004' /var/log/i1905d.log 2>/dev/null || echo 0", t=20)[:10])
print("bad-arg:", run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=20) or "0",
      "| gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=20)[:50])
print(run("cat /proc/loadavg; free | head -2 | cut -c1-56", t=20)[:200])
print("\nDONE-COMHOST (names the X_PRPLWARE-COM ODL host to start + WLD alive + gl-mesh subs frozen = next turn: start that host -> initialized -> 195 window)")

