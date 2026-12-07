"""beryl_gl_coretype.py - READ-ONLY.
 [1] core.lua file type: text vs compiled (magic + head bytes)
 [2] how gl-mesh log level is set (launcher + uci + any log.set_level in plain modules)
 [3] rotated gl-mesh logs: did WLD-SYNC / empty response / on_wld EVER appear?
 [4] WLD log: is 'initialized change event' firing now (9104)?
 [5] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard + gl pid ==")
print(R("echo gl-pids=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] core.lua: text or compiled? ==")
C = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/core.lua"
print(R("file " + C + " 2>/dev/null; echo ---magic---; head -c 16 " + C + " | od -An -tx1 2>/dev/null; echo ---first-line-as-text---; head -c 80 " + C + " | tr -d '\\0' | head -c 80; echo; echo ---is-it-executable-by-eco---; head -1 " + C + " 2>/dev/null | tr -d '\\0'", t=20)[0])
print("list all gl/mesh modules + their types:")
print(R("cd /opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh && for f in *.lua; do m=$(head -c 4 \"$f\" | od -An -c | tr -d ' '); echo \"$f :: $(head -c 24 \"$f\" | tr -d '\\0' | head -c 24)\"; done", t=25)[0])

print("\n== [2] gl-mesh log level mechanism ==")
print(R("cat /opt/mtkmesh/boot_glmesh.lua; echo ---runsh---; cat /opt/mtkmesh/run-glmesh.sh", t=20)[0])
print("uci gl-mesh log fields:")
print(R("uci show gl-mesh 2>/dev/null | grep -aiE 'log|level|debug'", t=20)[0])
print("log.set_level / set_log_level calls in plain modules:")
print(R("grep -rn 'set_level\\|log_level\\|LOG_LEVEL\\|set_log' /opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/ 2>/dev/null | grep -av binary | head", t=25)[0])

print("\n== [3] rotated gl-mesh logs: any WLD-SYNC / empty response / on_wld EVER ==")
print(R("grep -ah 'WLD-SYNC\\|empty response\\|on_wld\\|mesh initialized' /var/log/gl-mesh* 2>/dev/null | tail -15; echo ---count---; grep -ahc 'WLD-SYNC' /var/log/gl-mesh* 2>/dev/null | tr '\\n' ' '", t=30)[0])

print("\n== [4] WLD (9104) now firing initialized change event? ==")
print(R("grep -a 'initialized change event\\|Initialized' /var/log/gl-mesh-wld 2>/dev/null | tail -6; echo ---sup---; grep -a 'initialized' /var/log/gl-wldsup.log 2>/dev/null | tail -4", t=20)[0])

print("\n== [5] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-CORETYPE (core.lua text->patchable / compiled->need-another-way; WLD-SYNC ever-logged?; log level path)")
b.close()
