"""beryl_gl_restore_odl.py - URGENT: restore stock wld_definitions.odl (inline-resolver version broke WLD parse).
 [1] restore island stock ODL (bare %read-only bool Initialized;) to /etc/amx/wld
 [2] restart WLD; verify COM objects back (~118) + no ODL syntax error + initialized event
 [3] restore amx.lua to clean .bak11 original (drop the diagnostic shim)
 [4] restart gl-mesh clean; confirm healthy (initialized still false is EXPECTED)
 [5] guard + health
"""
import os, sys, time, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    out = R("ps|grep -a "+pat+"|grep -av grep|awk '{print $1}'", t=15)[0]
    return [p for p in out.split() if p.isdigit()]

WDEF = "/etc/amx/wld/wld_definitions.odl"
STOCK = "/opt/mtkmesh/island/etc/amx/wld/wld_definitions.odl"
A1 = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua"
A2 = "/usr/local/lib/lua/5.4/gl/mesh/amx.lua"

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] restore stock ODL ==")
print(R("cp " + STOCK + " " + WDEF + " && echo restored-stock; grep -n 'Initialized' " + WDEF, t=15)[0])

print("\n== [2] restart WLD + health ==")
old_wld = pids("boot_wld")
if old_wld:
    print(R("kill " + " ".join(old_wld) + " 2>&1; echo killed-wld", t=15)[0])
time.sleep(14)
new_wld = pids("boot_wld")
print("new-wld=" + ",".join(new_wld))
com_ok = False
for i in range(8):
    ct = R("ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'", t=15)[0].strip()
    print("  check%d: COM=%s" % (i, ct or "0"))
    if ct and int(ct) > 50:
        com_ok = True
        break
    time.sleep(5)
print("ODL parse (last 3 wldsup):")
print(R("tail -4 /var/log/gl-wldsup.log", t=15)[0])
print("init event fired?")
print(R("grep -a 'initialized change event sent' /var/log/gl-mesh-wld | tail -1", t=15)[0])

print("\n== [3] restore clean amx.lua (.bak11, drop diagnostic shim) ==")
print(R("cp " + A1 + ".bak11 " + A1 + " 2>/dev/null; cp " + A2 + ".bak11 " + A2 + " 2>/dev/null; echo restored-amx; "
        "grep -ac 'AMX-SHIM' " + A1 + " " + A2 + " 2>/dev/null | tr '\\n' ' '", t=15)[0])

print("\n== [4] restart gl-mesh clean ==")
cur = pids("boot_glmesh")
if cur:
    print(R("kill " + " ".join(cur) + " 2>&1; echo killed-gl", t=15)[0])
time.sleep(4)
c = b.client if b.client else b.connect()
ch, o, e = c.exec_command("cd /opt/mtkmesh && setsid sh /opt/mtkmesh/run-glmesh.sh </dev/null >/tmp/gl-mesh-start.log 2>&1", timeout=15)
time.sleep(3); ch.close()
time.sleep(5)
new_gl = pids("boot_glmesh")
print("new-gl=" + ",".join(new_gl))
print(R("ubus call gl-mesh status 2>&1 | grep -a 'initialized\\|code'", t=20)[0])

print("\n== [5] guard + health ==")
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=" + nb + "; cat /proc/loadavg", t=25)[0])
print("\nDONE-RESTORE-ODL com_ok=" + str(com_ok) + " wld=" + ",".join(new_wld) + " gl=" + ",".join(new_gl))
b.close()
