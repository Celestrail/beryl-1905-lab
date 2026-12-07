"""beryl_gl_amxread.py - READ-ONLY. Read amx.lua connect/startup region; determine which copy gl-mesh loads.
 [1] boot_glmesh.lua full text (package.path order)
 [2] amx.lua in island vs native copy: existence, sha, which is first on path
 [3] amx.lua: connect_uri def, its call sites, rescan/startup flow (line-numbered)
 [4] guard + health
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

print("\n== [1] boot_glmesh.lua ==")
print(R("cat /opt/mtkmesh/boot_glmesh.lua", t=30)[0])

print("\n== [2] amx.lua copies (sha + size) ==")
for p in ("/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua",
          "/usr/local/lib/lua/5.4/gl/mesh/amx.lua"):
    print(R("ls -la %s 2>&1; sha256sum %s 2>&1 | cut -c1-12" % (p, p), t=30)[0])

print("\n== [3] amx.lua connect/startup region (line-numbered) ==")
A = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua"
print(R("wc -c " + A + "; head -c 64 " + A + " | head -2", t=30)[0])
print(R("grep -n 'connect_uri\\|route_uri\\|WLD_URI\\|UBUS_URI\\|has_subscriptions\\|state.connected\\|load_backend_dir\\|rescan\\|function init\\|return M' " + A + " | head -40", t=30)[0])
# pull the 60 lines around the first 'connect_uri = function' call region
out = R("grep -n 'connect_uri = function' " + A + " | head -1 | cut -d: -f1", t=20)[0].strip()
if out:
    print("--- around def ---")
    print(R("sed -n " + str(max(1,int(out)-4)) + "," + str(int(out)+24) + "p " + A, t=30)[0])
out2 = R("grep -n 'while has_subscriptions' " + A + " | head -1 | cut -d: -f1", t=20)[0].strip()
if out2:
    print("--- around connect loop ---")
    print(R("sed -n " + str(max(1,int(out2)-12)) + "," + str(int(out2)+16) + "p " + A, t=30)[0])
# startup: where init happens / rescan called at boot
print(R("grep -n 'amx_rescan\\|rescan()\\|M.init\\|init()\\|startup' " + A + " | head -12", t=20)[0])

print("\n== [3b] amx.lua lines 440-475 (connect_uri) + 530-560 (read path) ==")
print(R("sed -n '440,475p' " + A, t=30)[0])
print(R("sed -n '530,565p' " + A, t=30)[0])

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-AMXREAD (line-precise patch point named; the loaded copy is confirmed -> patch that copy, .bak, restart gl-mesh only)")
b.close()
