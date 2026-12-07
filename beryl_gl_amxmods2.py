"""AMX modules gap: ship /usr/lib/amx/modules tree from PC fs; restore island-original launchers; ordered restart;
verify X_PRPLWARE-COM_WiFiController object + gl-mesh init + topology.
[0] PC: module inventory + wld.odl import lines (which .so needed)
[1] ship .so -> /usr/lib/amx/modules (+ pcm-manager subdir); sha-verify
[2] wld.odl import audit vs what's now present; amxrt module-dir mechanism (env? config?)
[3] restore island-original launchers (devinfo=amxrt device-info.odl; wld=eco wld.lua w/ PRE) + island/lib on LD
[4] ordered: devinfo -> wld -> i1905d -> gl-mesh single; per-stage logs
[5] VERIFY: ubus X_PRPLWARE objects; gl-mesh sub-errs STOP; initialized; get_topology; onbd
[6] load-spinner check + crash guard + health
TRIM-LEDGER += /usr/lib/amx/modules/{mod-dmext,mod-dmproxy,mod-pcm-svc,mod-pcm-json,mod-pcm-xml}.so"""
import os, sys, time, re, hashlib, base64
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
ROOT = os.getcwd(); I = "/opt/mtkmesh/island"
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")
FULLLD = I + "/lib:" + I + "/usr/lib:" + I + "/usr/local/lib:/usr/lib"

def run(c, t=200, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(6)

def ship(rel, label):
    src = os.path.join(ROOT, "mtk4113_fs", *rel.split("/"))
    blob = open(src, "rb").read()
    want = hashlib.sha256(blob).hexdigest()
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    dst = "/" + rel
    c.exec_command("mkdir -p $(dirname %s)" % dst, timeout=20)[1].channel.recv_exit_status()
    std, out, err = c.exec_command("cat > %s" % dst, timeout=60)
    std.write(blob); std.flush(); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status()
    got = c.exec_command("sha256sum %s | cut -d' ' -f1" % dst, timeout=20)[1].read().decode().strip()
    c.close()
    print("%s bytes=%d rc=%s sha=%s %s" % (label, len(blob), rc, got[:16], "MATCH" if got == want else "MISMATCH"))
    return got == want

mods = [
    "usr/lib/amx/modules/mod-dmext.so",
    "usr/lib/amx/modules/mod-dmproxy.so",
    "usr/lib/amx/modules/mod-pcm-svc.so",
    "usr/lib/amx/pcm-manager/modules/mod-pcm-json.so",
    "usr/lib/amx/pcm-manager/modules/mod-pcm-xml.so",
]
print("== [1] ship AMX backend modules ==")
ok = True
for m in mods:
    ok = ship(m, "mod " + os.path.basename(m)) and ok
print("all-shipped:", ok)
print(run("chmod 755 /usr/lib/amx/modules/*.so /usr/lib/amx/pcm-manager/modules/*.so 2>/dev/null; "
          "LD_LIBRARY_PATH=%s ldd /usr/lib/amx/modules/mod-dmext.so 2>&1 | grep -a 'not found' | head -5 || echo dmext-resolved" % FULLLD, t=40)[:400])

print("\n== [2] wld.odl imports vs present modules; module-dir mechanism ==")
print("wld.odl imports:", run("grep -anE '^import|import \\'' /etc/amx/wld/wld.odl 2>/dev/null | head -10; "
      "grep -aoE 'mod-[a-z0-9-]+\\.so' /etc/amx/wld/*.odl /etc/amx/device-info/*.odl 2>/dev/null | sort -u", t=40)[:500])
print("amxrt module dir env:", run("strings %s/usr/bin/amxrt 2>/dev/null | grep -aiE 'AMX_|modules|module_dir|MODULE' | sort -u | head -12" % I, t=40)[:500])

print("\n== [3] restore island-original launchers (with island/lib on LD) ==")
GLUA = I + "/usr/local/lib/lua/5.4"
LA_DEV = ("#!/bin/sh\ncd /\nexport PATH=/opt/mtkmesh/bin:$PATH\n"
          "export LD_LIBRARY_PATH=%s\n"
          "export ModelName=$(cat /proc/gl-hw-info/model 2>/dev/null) SerialNumber=$(cat /proc/gl-hw-info/device_mac 2>/dev/null)\n"
          "exec %s/usr/bin/amxrt /etc/amx/device-info/device-info.odl\n" % (FULLLD, I))
PRE = ('package.path="%s/?.lua;%s/?/init.lua;"..package.path; '
       'package.cpath="%s/?.so;%s/?/init.so;"..package.cpath; ' % (GLUA, GLUA, GLUA, GLUA))
LA_WLD = ("#!/bin/sh\ncd /\nexport PATH=/opt/mtkmesh/bin:$PATH\n"
          "export LD_LIBRARY_PATH=%s\nexport PRPLMESH_DIR=/opt/prplmesh\n"
          "PRE='%s'\nexec %s/usr/bin/eco -e \"$PRE\" /etc/amx/wld/wld.lua\n" % (FULLLD, PRE, I))
def cat(p, s):
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    std, out, err = c.exec_command("cat > %s" % p, timeout=40)
    std.write(s.encode()); std.flush(); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status(); c.close(); return rc
print("rc dev=%s wld=%s" % (cat("/opt/mtkmesh/run-devinfo.sh", LA_DEV), cat("/opt/mtkmesh/run-wld.sh", LA_WLD)))
print(run("chmod 755 /opt/mtkmesh/run-devinfo.sh /opt/mtkmesh/run-wld.sh; cat /opt/mtkmesh/run-wld.sh", t=30)[:500])

print("\n== [4] ordered restart (kill devinfo/wld/i1905d/glmesh, then chain) ==")
print(run("for p in $(ps | grep -aE 'run-devinfo|run-wld|boot_i1905d|boot_glmesh|island/usr/bin/amxrt' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done; sleep 2; echo killed", t=40)[:150])
print("[4a] devinfo:", run("setsid sh /opt/mtkmesh/run-devinfo.sh >/var/log/gl-devinfo.log 2>&1 </dev/null & sleep 12; "
      "ps -o pid,args | grep -a 'amxrt' | grep -av grep | head -2 || echo DEAD; tail -6 /var/log/gl-devinfo.log", t=60)[:700])
print("[4b] wld:", run("setsid sh /opt/mtkmesh/run-wld.sh >/var/log/gl-wld.log 2>&1 </dev/null & sleep 30; "
      "ps -o pid,args | grep -aE 'wld' | grep -av grep | head -3 || echo DEAD; tail -12 /var/log/gl-wld.log", t=120)[:1400])
print("[4c] i1905d:", run("setsid sh /opt/mtkmesh/run_i1905d.sh >/var/log/gl-i1905d.log 2>&1 </dev/null & sleep 20; "
      "ps | grep -a 'boot_i1905d' | grep -av grep | head -1 || echo I19-DEAD; tail -4 /var/log/i1905d.log 2>/dev/null", t=90)[:700])
print("[4d] gl-mesh:", run("setsid sh /opt/mtkmesh/run_glmesh.sh >/var/log/gl-mesh-run.log 2>&1 </dev/null & sleep 45; "
      "ps | grep -a 'boot_glmesh' | grep -av grep | head -1 || echo GL-DEAD; "
      "tail -250 /var/log/gl-mesh | grep -ac 'subscription activation failed' || echo 0; "
      "tail -12 /var/log/gl-mesh", t=180)[:1600])

print("\n== [5] VERIFY ==")
print("ubus X_PRPLWARE:", run("ubus list 2>/dev/null | grep -aiE 'X_PRPLWARE' | tr '\\n' ' '; echo; count=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE'); echo prplware-objects=$count", t=40)[:600])
st = run("ubus call gl-mesh status 2>&1 | head -60", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
cod = re.search(r'"code"\s*:\s*"(\d+)"', st or "")
print("initialized:", ini.group(1) if ini else "?", "| onbd code:", cod.group(1) if cod else "(none)")
print("get_topology:", run("ubus call gl-mesh get_topology 2>&1 | head -30", t=60)[:900])
print("enable_wps:", run("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -4", t=90)[:300])

print("\n== [6] load spinner + crash guard + health ==")
print("per-proc TIME top:", run("ps -o pid,time,args | sort -k2 -rn | head -8", t=30)[:900])
print("bad-arg:", run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0",
      "| gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=30)[:50])
print(run("cat /proc/loadavg; free | head -2 | cut -c1-56", t=30)[:220])
print("\nDONE-AMXMODS (mod-dmext resolves + X_PRPLWARE objects + gl-mesh initialized = JOIN WINDOW: unblock 195 w/ crash guard + PBC/onbd_scan)")

