"""beryl_gl_odlsrc.py - READ-ONLY. Which wld_definitions.odl copy is WLD actually loading?
 [1] boot_wld.lua content (what it dofiles + any ODL-dir env)
 [2] both wld_definitions.odl copies: Initialized line + sha
 [3] WLD log head: ODL load lines (dir it loaded from, parse of wld_definitions)
 [4] WLD process: ODL-related strings in its /proc maps? (which .odl paths)
 [5] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] boot_wld.lua ==")
print(R("cat /opt/mtkmesh/boot_wld.lua", t=15)[0])

print("\n== [2] both wld_definitions.odl copies ==")
for p in ("/etc/amx/wld/wld_definitions.odl", "/opt/mtkmesh/island/etc/amx/wld/wld_definitions.odl"):
    print(R("ls -la " + p + " 2>&1; sha256sum " + p + " 2>&1 | cut -c1-20; grep -n 'Initialized' " + p + " 2>&1", t=15)[0])

print("\n== [3] WLD log head (ODL load) ==")
print(R("head -30 /var/log/gl-mesh-wld 2>/dev/null; echo ---sup---; head -20 /var/log/gl-wldsup.log 2>/dev/null", t=15)[0])
print(R("grep -ai 'odl\\|definitions\\|controller' /var/log/gl-wldsup.log /var/log/gl-mesh-wld 2>/dev/null | head -15", t=15)[0])

print("\n== [4] WLD process cmdline + how ODL dir is chosen ==")
wpid = R("ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|head -1", t=15)[0].strip()
print("wld=" + wpid)
print(R("tr '\\0' ' ' < /proc/" + wpid + "/cmdline; echo; echo ---env-odl---; tr '\\0' '\\n' < /proc/" + wpid + "/environ | grep -ai 'odl\\|amx\\|wld'", t=15)[0])

print("\n== [5] rotated gl-mesh logs: did query_initialized EVER fire? ==")
print(R("grep -ah 'WLD-SYNC' /var/log/gl-mesh /var/log/gl-mesh.* /var/log/island-glmesh.log 2>/dev/null | tail -12", t=20)[0])

print("\n== [6] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=20)[0])
print("\nDONE-ODLSRC (which copy does WLD load -> patch the right one, or the right one is already patched)")
b.close()
