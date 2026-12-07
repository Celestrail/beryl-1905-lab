"""Read-only: VIE/CMDU constants + current onbd_code value. Build nothing yet."""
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

print("== [1] onbd.lua: OUI_TYPE_* / DATA_TYPE_* / CMDU constants ==")
print(bsh("strings /usr/local/lib/lua/5.4/gl/mesh/onbd.lua 2>/dev/null | grep -aE '^(OUI_TYPE|DATA_TYPE|CMDU|TLV|MSG|MCAST)' | head -40"))
print("-- fallback: dump the constant block region --")
print(bsh("strings /usr/local/lib/lua/5.4/gl/mesh/onbd.lua 2>/dev/null | head -60"))

print("\n== [2] i1905.lua: CMDU type names ==")
print(bsh("strings /usr/local/lib/lua/5.4/gl/mesh/i1905.lua 2>/dev/null | grep -aiE 'AP_AUTOCONFIGURATION|WSC|TOPOLOGY_DISCOVERY|VENDOR' | head -15"))

print("\n== [3] gl-mesh status: onbd_code field ==")
print(bsh("ubus call gl-mesh status 2>&1 | grep -aE 'code|remain|deadline|onb' -i | head -10"))
print("-- full status (bounded) --")
print(bsh("ubus call gl-mesh status 2>&1 | head -c 2500"))

b.close()
print("\nDONE")
