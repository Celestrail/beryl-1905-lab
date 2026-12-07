"""beryl_gl_usplib.py - READ-ONLY. Find libusp/libuspi on Beryl; check gl-mesh's AMX connect failures;
confirm /var/run/usp absence; verify which LD path gl-mesh uses. No restarts, no writes.
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=90):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=40)[0])

print("\n== [1] find libusp/libuspi anywhere on Beryl ==")
print(R("find / -name 'libusp*' 2>/dev/null; echo ---; find /opt/mtkmesh/island -name '*usp*' 2>/dev/null | head -20", t=90)[0])

print("\n== [2] /var/run/usp dir + pwhm_usp.sock parent ==")
print(R("ls -la /var/run/usp 2>&1 | head -5; ls -la /var/run/pwhm_usp.sock 2>&1; ls -la /var/run/ubus/ubus.sock 2>&1", t=40)[0])

print("\n== [3] gl-mesh AMX connect-failure lines (what died, and why) ==")
print(R("grep -aiE 'usp|reconnect|backend|connect' /var/log/gl-mesh | tail -20", t=40)[0])

print("\n== [4] gl-mesh process LD_LIBRARY_PATH + environ usp hints ==")
glpid = R("ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|head -1", t=20)[0].strip()
print("glpid=" + glpid)
print(R("tr '\\0' '\\n' < /proc/%s/environ | grep -aiE 'LD_LIBRARY|PATH=' | head; "
        "echo ---amx-libs-maps---; grep -ac 'libamx' /proc/%s/maps" % (glpid, glpid), t=40)[0])

print("\n== [5] does WLD's own maps show libusp? (server-side usp may be self-contained) ==")
wpid = R("ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|head -1", t=20)[0].strip()
print("wpid=" + wpid)
print(R("grep -a 'usp' /proc/%s/maps | awk '{print $NF}' | sort -u | head; echo ---; grep -ac 'libusp' /proc/%s/maps" % (wpid, wpid), t=40)[0])

print("\n== [6] island usr/lib listing (candidate lib homes) ==")
print(R("ls -la /opt/mtkmesh/island/usr/lib/ 2>/dev/null | head -30; echo ---local---; ls /opt/mtkmesh/island/usr/local/lib 2>/dev/null | head", t=40)[0])

print("\n== [7] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-USPLIB (lib found -> LD-path fix; not found anywhere -> check island fs on PC mtk4113_fs before shipping)")
b.close()
