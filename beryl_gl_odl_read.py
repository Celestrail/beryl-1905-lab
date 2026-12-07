"""beryl_gl_odl_read.py - READ-ONLY.
 [1] controller.odl: X_PRPLWARE-COM_WiFiController object def (Network.Device subtree)
 [2] 01_device-wifi_prplmesh_mapping.odl: full text
 [3] gl-mesh log: exact WLD-SYNC trigger condition (strings in core.lua around 'trigger')
 [4] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=20)[0])

print("\n== [1] controller.odl: WiFiController object (first 80 lines) ==")
print(R("head -80 /etc/amx/wld/controller.odl 2>&1", t=20)[0])

print("\n== [1b] controller.odl: Network.Device subtree ==")
print(R("grep -n -A5 'object Network\\|object Device\\|Initialized' /etc/amx/wld/controller.odl | head -40", t=20)[0])

print("\n== [2] mapping ODL full text ==")
print(R("cat /etc/amx/wld/01_device-wifi_prplmesh_mapping.odl 2>&1", t=20)[0])

print("\n== [3] core.lua: WLD-SYNC trigger condition ==")
# The trigger string is in the compiled core.lua. Let me look at the exact context.
C = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/core.lua"
print(R("strings " + C + " | grep -aiB2 -A2 'trigger' | head -30", t=30)[0])
print(R("strings " + C + " | grep -ai 'wld_initialized\\|on_wld_init\\|query.*init\\|trigger' | sort -u | head -20", t=30)[0])

print("\n== [4] ANY WLD/error/empty lines in gl-mesh log (all levels) ==")
print(R("grep -aiE 'WLD|empty|fail|error|Initialized|trigger' /var/log/gl-mesh | tail -20", t=20)[0])

print("\n== [5] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-ODLREAD (exact ODL structure + whether WLD-SYNC query is gated behind an i1905d event)")
b.close()
