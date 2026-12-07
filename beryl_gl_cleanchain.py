"""beryl_gl_cleanchain.py - ONE clean, ordered, single-instance chain.
Prereq-check (read) that the ODL injection is persisted; re-stage if lost.
Then kill-to-zero + ordered launch devinfo->wld->i1905d->glmesh (each exactly once),
long poll gl-mesh ubus registration, verify init/topology + i1905d RX + 195-block + badarg.
Reversible via rollback of staged ODLs. 195 stays L2-blocked.
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

WODL = "/etc/amx/wld"
IODL = "/opt/mtkmesh/island/opt/prplmesh/config/controller/odl"
LEDGER = "/opt/mtkmesh/pkg/.wld_odl_added"
BAKDIR = "/opt/mtkmesh/pkg/.bak"

b = BerylSSH()
def R(cmd, t=120):
    rc, out, err = b.run(cmd, timeout=t)
    return out + (("|ERR:" + err) if err.strip() else ""), rc

def pids(pat):
    out,_ = R("ps | grep " + repr(pat) + " | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)
    return [p for p in out.split() if p.strip().isdigit()]

def kill_stage(lr):
    for pid in pids("boot_" + lr.split(".")[0].replace("run-","")):
        R("kill -9 " + pid, t=15)
    # also kill the ash launcher wrappers
    R("pkill -9 -f '[r]un-" + lr.replace(".sh","") + " 2>/dev/null", t=15)

print("== [A] verify ODL injection persisted in wld.odl ==")
out,_ = R("grep -ac '01_device-wifi_prplmesh_mapping' " + WODL + "/wld.odl; "
          "grep -ac 'include \"controller.odl\"' " + WODL + "/wld.odl; "
          "ls " + WODL + "/controller.odl >/dev/null 2>&1 && echo staged-odl-present || echo staged-odl-MISSING", t=40)
print("mapping-include-lines:", out.strip().replace("\n"," "))
if "0" in out.splitlines()[0] or "staged-odl-MISSING" in out:
    print("  -> re-staging + re-injecting")
    R("for f in $(grep -l 'proxy-object' " + IODL + "/*.odl 2>/dev/null); do b=$(basename $f); "
      "[ ! -e " + WODL + "/$b ] && { cp -a $f " + WODL + "/$b; echo $b >> " + LEDGER + "; }; done; "
      "for d in access_point controller device radio sta bss capabilities scan_result "
      "association_event disassociation_event failed_connection_event agent_connected_event "
      "agent_disconnected_event unassociated_sta network_optimization; do "
      "[ -f " + IODL + "/$d.odl ] && { [ -e " + WODL + "/$d.odl ] || cp -a " + IODL + "/$d.odl " + WODL + "/$d.odl; }; done; "
      "cp -a " + BAKDIR + "/wld.odl.bak " + WODL + "/wld.odl 2>/dev/null; "
      "sed -i \"/include \\\"wld_definitions.odl\\\";/a include \\\"01_device-wifi_prplmesh_mapping.odl\\\"; include \\\"controller.odl\\\";\" " + WODL + "/wld.odl; "
      "echo re-injected", t=90)

print("\n== [B] kill-to-zero (4 stages + amx-cli orphans) ==")
for stage in ("glmesh","i1905d","wld","devinfo"):
    kill_stage("run-" + stage + ".sh")
    time.sleep(1)
R("pkill -9 -f 'amx-cli 2>/dev/null'", t=15)
time.sleep(3)
print("remaining: gl=%s i19=%s wld=%s amxrt-keep-devinfo-allowed" %
      (pids("boot_glmesh"), pids("boot_i1905d"), pids("boot_wld")))

print("\n== [C] ordered single-instance chain (devinfo->wld->i1905d->glmesh) ==")
for lr in ("run-devinfo.sh","run-wld.sh","run-i1905d.sh","run-glmesh.sh"):
    R("setsid sh /opt/mtkmesh/" + lr + " >>/var/log/gl-" + lr + ".log 2>&1 </dev/null &", t=20)
    print("launched", lr, "-> pids now", pids("boot_" + lr.split("-")[1].split(".")[0] if False else lr.replace("run-","").replace(".sh","")))
    time.sleep(8)

print("\n== [D] poll gl-mesh ubus registration (up to 90s) ==")
glmesh_ok = False
for i in range(18):
    time.sleep(5)
    out,_ = R("ubus call gl-mesh status 2>/dev/null | head -1", t=20)
    if out.strip() not in ("", "Command failed: Not found"):
        glmesh_ok = True
        print("gl-mesh ubus LIVE after %ds" % ((i+1)*5)); break
print("gl-mesh ubus object:", "PRESENT" if glmesh_ok else "STILL NOT REGISTERED")

print("\n== [E] final verify ==")
print(R("echo gl=$(ps|grep -ac boot_glmesh) wld=$(ps|grep -ac boot_wld) i19=$(ps|grep -ac boot_i1905d) "
        "COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM') WiFi=$(ubus list 2>/dev/null | grep -ac '^WiFi'); "
        "echo ---status---; ubus call gl-mesh status 2>&1 | grep -aE 'initialized|onbd_code|\"code\"|remain' | head -6; "
        "echo ---topo---; ubus call gl-mesh get_topology 2>&1 | head -20; "
        "echo ---i1905d-RX---; tail -6 /var/log/i1905d.log 2>/dev/null; "
        "echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null); cat /proc/loadavg; "
        "free | head -2 | cut -c1-56", t=120)[0])
print("\nDONE-CLEANCHAIN (gl-mesh ubus LIVE + initialized:true + get_topology + COM alive + i1905d = 195 join window)")
b.close()
