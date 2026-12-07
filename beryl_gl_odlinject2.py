"""beryl_gl_odlinject2.py - inject COM-ODL includes into WLD root ODL, restart WLD only.
One controlled, auto-rolling-back operation. 195 stays L2-blocked.
 [0] baseline (195-block, badarg, COM/WiFi counts, wld pid)
 [1] find which staged ODLs carry the proxy-object alias; back up wld.odl
 [2] inject include lines into /etc/amx/wld/wld.odl (after wld_definitions include)
 [3] restart WLD only (single instance)
 [4] verify: WLD alive? ODL errors? COM objects? WiFi objects intact?
 [5] AUTO-ROLLBACK if COM==0 or WLD dead or WiFi dropped: restore wld.odl, rm staged ODLs, restart WLD
 [6] if COM>0: gl-mesh init/topo + crash guard
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

WODL = "/etc/amx/wld"
WROOT = WODL + "/wld.odl"
IODL = "/opt/mtkmesh/island/opt/prplmesh/config/controller/odl"
LEDGER = "/opt/mtkmesh/pkg/.wld_odl_added"
BAKDIR = "/opt/mtkmesh/pkg/.bak"

b = BerylSSH()
def R(cmd, t=120):
    rc, out, err = b.run(cmd, timeout=t)
    return out + (("|ERR:" + err) if err.strip() else ""), rc

def wld_pid():
    out,_ = R("ps | grep 'boot_wld' | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)
    return [p for p in out.split() if p.strip().isdigit()]

print("== [0] baseline ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
        "COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM') "
        "WiFi=$(ubus list 2>/dev/null | grep -ac '^WiFi'); "
        "echo wld-pids=" + "".join(wld_pid()), t=60)[0])

print("\n== [1] alias carriers + wld.odl backup ==")
out,_ = R("grep -l 'proxy-object' " + IODL + "/*.odl 2>/dev/null | sed 's|.*/||' | tr '\\n' ' '", t=40)
alias_files = [f for f in out.split() if f.strip()]
print("alias-carrying ODLs:", alias_files)
# also controller.odl includes the views
injects = alias_files + (["controller.odl"] if "controller.odl" not in alias_files else [])
out,_ = R("mkdir -p " + BAKDIR + "; cp -a " + WROOT + " " + BAKDIR + "/wld.odl.bak && echo wld.odl-backed-up; "
          "grep -n 'include' " + WROOT + " | head", t=40)
print(out)

print("\n== [2] inject include lines into wld.odl ==")
lines = " ".join('include "%s";' % f for f in injects)
out,_ = R("sed -i '/include \"wld_definitions.odl\";/a\\\n" + lines + "' " + WROOT +
          " && grep -n 'include' " + WROOT, t=40)
print(out)

print("\n== [3] restart WLD only ==")
for pid in wld_pid():
    R("kill -9 " + pid, t=20)
time.sleep(2)
out,_ = R("setsid sh /opt/mtkmesh/run-wld.sh >>/var/log/gl-run-wld.log 2>&1 </dev/null & sleep 15; "
          "echo wld-pids=" + "".join(wld_pid()) + "; tail -6 /var/log/gl-run-wld.log; "
          "grep -aE 'WLD' /var/log/gl-run-wld.log | tail -4", t=60)
print(out)

print("\n== [4] verify WLD + ODL objects ==")
time.sleep(10)
out,_ = R("echo COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM') "
          "WiFi=$(ubus list 2>/dev/null | grep -ac '^WiFi') "
          "wld=$(ps|grep -ac boot_wld); "
          "echo ---wld-stdout---; tail -4 /var/log/gl-run-wld.log; "
          "echo ---odl-errors---; grep -aiE 'error|fail|import|unknown' /var/log/gl-run-wld.log 2>/dev/null | tail -8", t=60)
print(out)

com,_ = R("ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'", t=30)
wifi,_ = R("ubus list 2>/dev/null | grep -ac '^WiFi'", t=30)
wld_ok = len(wld_pid()) >= 1
if com.strip() in ("0","") or wifi.strip() in ("0","") or not wld_ok:
    print("\n== [5] AUTO-ROLLBACK ==")
    R("cp -a " + BAKDIR + "/wld.odl.bak " + WROOT + " && echo wld.odl-restored", t=40)
    R("while read -r f; do rm -f " + WODL + "/$f && echo 'rm $f'; done < " + LEDGER + " 2>/dev/null; rm -f " + LEDGER, t=60)
    for pid in wld_pid():
        R("kill -9 " + pid, t=20)
    time.sleep(2)
    R("setsid sh /opt/mtkmesh/run-wld.sh >>/var/log/gl-run-wld.log 2>&1 </dev/null & sleep 15", t=60)
    out,_ = R("echo post-rollback: COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM') "
              "WiFi=$(ubus list 2>/dev/null | grep -ac '^WiFi') wld=$(ps|grep -ac boot_wld)", t=60)
    print(out)
else:
    print("\n== [5] OK - COM alias live, no rollback ==")

print("\n== [6] gl-mesh init + crash guard + health ==")
print(R("echo init=$(ubus call gl-mesh status 2>/dev/null | grep -ac 'initialized\": true'); "
        "ubus call gl-mesh status 2>&1 | grep -aE 'initialized|onbd_code|code' | head -4; "
        "ubus call gl-mesh get_topology 2>&1 | head -8; "
        "echo badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
        "195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block); cat /proc/loadavg; "
        "free | head -2 | cut -c1-56", t=90)[0])
print("\nDONE-ODLINJECT (COM>0 + initialized:true + get_topology = 195 join window; else rollback confirmed clean)")
b.close()
