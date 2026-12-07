"""beryl_gl_src_read.py - READ-ONLY. Read the 3 source sites that decide the Initialized DM-GET,
so option-1's patch is minimal + correct. No restarts, no writes.
 [1] wld_definitions.odl : Initialized property block (getter? default? action?)
 [2] wld.lua : how 'initialized' state is set/exposed (set Initialized / dm:set / get_initialized)
 [3] gl/mesh/core.lua : the amx_get_dm(WiFi / EndPoint) call site + what it does on empty
 [4] mod-amxb-usp backend strings : what triggers the client CONNECT to pwhm_usp.sock
     (does it need a config/uri? does it connect lazily on first DM op?)
 [5] guard + health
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

print("\n== [1] wld_definitions.odl: Initialized property ==")
print(R("grep -n -B2 -A6 'Initialized' /etc/amx/wld/wld_definitions.odl", t=30)[0])

print("\n== [2] wld.lua: initialized state set/get ==")
# wld.lua is a compiled LuaT chunk; use strings
print(R("strings /etc/amx/wld/wld.lua 2>/dev/null | grep -aiE 'initialized|set_init|get_init|dm:set|dm_set|set_initialized|Initialized' | sort -u | head -20", t=40)[0])
print(R("strings /etc/amx/wld/wld.lua 2>/dev/null | grep -aiE 'InitialSSIDSynced|SSIDReady|initial_ssid_ready' | sort -u | head -12", t=40)[0])

print("\n== [3] gl/mesh/core.lua: DM-GET call site (strings around query_initialized) ==")
GLUA = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh"
print(R("strings " + GLUA + "/core.lua 2>/dev/null | grep -aiE 'query initialized|Initialized|WLD-SYNC|empty response|amx_get_dm|WiFi|EndPoint|ConnectionStatus' | head -24", t=40)[0])

print("\n== [4] USP client connect trigger (mod-amxb-usp.so) ==")
print(R("strings /usr/bin/mods/usp/mod-amxb-usp.so 2>/dev/null | grep -aiE 'pwhm_usp|connect|usp|listen|uri|sock|backend|register|dm_get|dm_proxy|subscribe' | sort -u | head -30", t=40)[0])

print("\n== [5] how WLD's usp server registers + gl-mesh's amx.lua DM backend config ==")
print(R("strings " + GLUA + "/amx.lua 2>/dev/null | grep -aiE 'usp|ubus|backend|uri|dm|proxy|get_dm|connect|scan|backend-dir' | sort -u | head -30", t=40)[0])
print(R("grep -aE 'backend-dir|uris|listen|usp:' /etc/amx/wld/wld.odl /etc/amx/device-info/device-info.odl 2>/dev/null", t=30)[0])

print("\n== [6] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-SRCREAD (the exact minimal option-1 patch is now nameable: ODL getter vs usp-connect-config vs gl-mesh amx backend re-scan)")
b.close()
