"""beryl_gl_sub_read.py - READ-ONLY. Read the full M.subscribe function + dispatch_events from amx.lua.
 [1] M.subscribe full body (lines 595-645)
 [2] dispatch_events full body (lines 80-120)
 [3] state.subscriptions / core_subscriptions structure
 [4] how core.subscribe is called (exact args)
 [5] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

A = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua"

print("== [0] guard ==")
print(R("echo gl-pids=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] M.subscribe full body (lines 590-650) ==")
print(R("sed -n '590,650p' " + A, t=20)[0])

print("\n== [2] dispatch_events body (lines 80-130) ==")
print(R("sed -n '80,130p' " + A, t=20)[0])

print("\n== [3] state structure (lines 15-35) ==")
print(R("sed -n '15,35p' " + A, t=20)[0])

print("\n== [4] core.subscribe call sites ==")
print(R("grep -n 'core.subscribe' " + A, t=20)[0])
# Read 6 lines around each call
for line in [279]:
    print(R("sed -n " + str(line-3) + "," + str(line+6) + "p " + A, t=15)[0])

print("\n== [5] what path does gl-mesh main.lua/core.lua subscribe to? ==")
# main.lua is likely plain text too
ML = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/main.lua"
print(R("head -c 4 " + ML + " | od -An -c | head -1; echo ---; "
        "grep -n 'subscribe\\|X_PRPLWARE\\|WiFiController\\|Network.Device' " + ML + " | head -15", t=20)[0])

print("\n== [6] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-SUBREAD (exact M.subscribe API + the co-subscription patch is now writable)")
b.close()
