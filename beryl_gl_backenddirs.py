"""beryl_gl_backenddirs.py - READ-ONLY. Find BACKEND_DIRS value in amx.lua + verify .so in both dirs."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=60):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
A = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua"
print("== BACKEND_DIRS def + surrounding lines ==")
print(R("grep -n 'BACKEND_DIRS' " + A, t=30)[0])
print("\n== lines 15-50 (top of amx.lua) ==")
print(R("sed -n '15,50p' " + A, t=30)[0])
print("\n== backend dirs .so files ==")
print(R("ls -la /usr/bin/mods/amxb/ 2>&1; echo ---; ls -la /usr/bin/mods/usp/ 2>&1", t=30)[0])
print("\n== guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=30)[0])
b.close()
