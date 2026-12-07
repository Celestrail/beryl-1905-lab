"""Verify the STANDARD WPS/PBC onboarding path (independent of the preconfig gate).
i1905d.lua is source (log line refs map), so grep it for WSC/PBC/pairing + scan-success.
Also probe gl-mesh's WPS state. Read-only."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] i1905d.lua: WSC/PBC/pairing handling ==")
print(bsh("grep -aniE 'wsc|wps|pbc|pairing|m2|M2|push_button|on_pairing|AP_AUTOCONFIG' /usr/local/lib/lua/5.4/gl/mesh/i1905d.lua 2>/dev/null | head -40"))
print("-- is i1905d.lua source or bytecode? --")
print(bsh("head -c 60 /usr/local/lib/lua/5.4/gl/mesh/i1905d.lua 2>/dev/null | od -c | head -3"))

print("\n== [2] onbd scan SUCCESS criteria (what ends a scan 'success') ==")
print(bsh("grep -aniE 'success|scan_finish|cntr_finish_scan|candidate|direct_candidate' /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>/dev/null | grep -aviE '^[0-9]+:.\\{0,4\\}[^a-z]' | head -30"))
# it's bytecode; try to pull readable strings around 'success'
print("-- readable string hits --")
print(bsh("strings /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>/dev/null | grep -aiE 'success|direct_candidate|preconfig|wps|pairing|new_join' | head -30"))

print("\n== [3] gl-mesh WPS state ==")
print(bsh("ubus -v list gl-mesh 2>/dev/null | grep -aiE 'wps|pairing|join|onbd' | head -15"))
print("-- onbd_scan_status (read-only) --")
print(bsh("ubus call gl-mesh onbd_scan_status 2>&1 | head -10"))

print("\n== [4] is a WSC device present / wpa_supplicant WPS? ==")
print(bsh("ls /etc/config/ 2>/dev/null | grep -iE 'wps|wsc'; which wps_upnp wscd 2>/dev/null; ls /usr/bin/*wsc* /usr/sbin/*wsc* /usr/bin/*wps* 2>/dev/null | head"))

b.close()
print("\nDONE")
