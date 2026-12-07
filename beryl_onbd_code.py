"""Read-only: the onboarding-CODE path (separate from direct-adopt preconfig gate).
How Beryl generates/validates onbd_code, and whether that path is gated.
Also the refresh_onbd_code ubus schema. NO mutations."""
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

print("== [1] gl-mesh binary: onbd_code strings ==")
print(bsh("strings /usr/sbin/gl-mesh 2>/dev/null | grep -aiE 'onbd_code|onboarding_code|refresh_onbd|code_remain|CODE|pairing_code|pin' | sort -u | head -40"))

print("\n== [2] which lua modules reference onbd_code ==")
print(bsh("grep -rliaE 'onbd_code|refresh_onbd|code_remain' /usr/local/lib/lua/5.4/gl/ /usr/lib/lua/ 2>/dev/null | head"))
print("-- string hits in the mesh tree --")
print(bsh("for f in /usr/local/lib/lua/5.4/gl/mesh/core.lua /usr/local/lib/lua/5.4/gl/mesh/vendor.lua /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua; do echo \"### $f\"; strings \"$f\" 2>/dev/null | grep -aiE 'onbd_code|code_remain|refresh_onbd|code' | sort -u | head -20; done"))

print("\n== [3] refresh_onbd_code ubus schema ==")
print(bsh("ubus -v list gl-mesh 2>/dev/null | grep -aiE 'refresh_onbd_code|onbd_code|wps|pairing' | head"))

print("\n== [4] current onbd_code value (if any readable state) ==")
print(bsh("ubus call gl-mesh onbd_scan_status 2>&1 | head; echo --; uci show gl-mesh 2>/dev/null | grep -aiE 'code|wps|pair' | head"))

b.close()
print("\nDONE")
