"""beryl_gl_wldinit.py - name the 'WLD initialized' signal gl-mesh controller waits on,
and check whether it's published. 195 stays blocked.
 [1] controller.lua around on_wld_initialized_cntr: which AMX path / property / event it keys on
 [2] set_initialized call-site in core.lua (what flips it true)
 [3] does WLD expose an 'initialized'/state object on ubus now? search ubus for it
 [4] mesh-utils wld_initialized lines 1268/1274 context
 [5] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=90):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
I = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh"

print("== [1] controller.lua on_wld_initialized_cntr context ==")
# dump strings around the symbol to see the AMX path it subscribes to
print(R("strings -a " + I + "/controller.lua 2>/dev/null | grep -anE 'wld initialized|on_wld_initialized|set_initialized|X_PRPLWARE-COM_WiFiController|Initialized|initialized|wifi_status|repeater' | head -30", t=40)[0])
print(R("strings -a " + I + "/controller.lua 2>/dev/null | grep -an 'amx_get_dm\\|get_dm\\|query\\|subscribe' | head -20", t=40)[0])

print("\n== [2] core.lua set_initialized call-site ==")
print(R("strings -a " + I + "/core.lua 2>/dev/null | grep -anE 'set_initialized|initialized|on_wld_initialized|mesh initialized' | head -14", t=40)[0])

print("\n== [3] does WLD expose an 'initialized'/state object on ubus now? ==")
print(R("ubus list 2>/dev/null | grep -aiE 'wld|initializ|wifi$|^WiFi$|Device$|topology|agent' | head -20; "
        "echo ---; ubus list 2>/dev/null | grep -ac 'X_PRPLWARE'; "
        "echo ---try-call---; ubus call X_PRPLWARE-COM_WiFiController status 2>&1 | head -4", t=40)[0])

print("\n== [4] mesh-utils wld_initialized 1268/1274 context ==")
print(R("strings -a " + I + "/mesh-utils.lua 2>/dev/null | grep -anE 'wld_initialized|Initialized|wifi_status|repeater_type|on_wld' | head -20", t=40)[0])

print("\n== [5] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-WLDINIT (names the exact WLD-initialized signal + whether published -> the single bridge to initialized:true)")
b.close()
