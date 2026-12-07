"""beryl_gl_dmget.py - READ-ONLY. Find the DM-proxy ubus object amxrt registers and whether a
DM GET returns a value (WiFi.Initialized / WiFi.EndPoint.ConnectionStatus). Split hub vs client.
 [0] guard + proc truth
 [1] full ubus list filtered: dm/proxy/amx roots + WiFi/Device/X_PRPLWARE roots
 [2] for likely DM-proxy objects: `ubus call <o> info` -> method set
 [3] invoke a DM GET for WiFi.Initialized through the found proxy object+method
 [4] amx-cli: learn real syntax (help) then plain `get WiFi.Initialized` / `get X_PRPLWARE-COM_WiFiController`
 [5] WLD LUA getter resolvability: does wld_definitions Initialized <!LUA> block reference a resolvable function
 [6] guard + health
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=120):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    out,_ = R("ps | grep " + repr(pat) + " | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)
    return [p for p in out.split() if p.strip().isdigit()]

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); "
        "echo amxrt=$(ps|grep -a 'island/usr/bin/amxrt'|grep -av grep|wc -l) "
        "wld=$(ps|grep -ac boot_wld) gl=$(ps|grep -ac boot_glmesh) i19=$(ps|grep -ac boot_i1905d)", t=40)[0])

print("\n== [1] ubus objects: dm/proxy/amx + roots ==")
inv = R("ubus list 2>/dev/null | sort", t=40)[0]
objs = [l.strip() for l in inv.splitlines() if l.strip()]
dmlike = [o for o in objs if any(k in o.lower() for k in ("dm","proxy","amx","devinfo","deviceinfo"))]
roots = [o for o in objs if o in ("WiFi","Device","X_PRPLWARE-COM_WiFiController","X_PRPLWARE-COM_Controller")]
print("dm/proxy/amx-objects (%d): %s" % (len(dmlike), " ".join(dmlike[:20])))
print("roots: %s" % " ".join(roots))
print("total objects:", len(objs))

print("\n== [2] DM-proxy object methods (info) ==")
for o in dmlike[:6]:
    out = R("timeout 8 ubus call %s info 2>&1 | head -6" % o, t=20)[0]
    print("%-40s -> %s" % (o, out.strip().replace("\n"," | ")[:160]))

print("\n== [3] DM GET via found proxy (WiFi.Initialized) ==")
for o in dmlike[:4]:
    for m in ("get","get_dm","dm_get","amxd_dm_get_root","dm_get_root","get_property"):
        out = R("timeout 6 ubus call %s %s '{\"object\":\"WiFi\",\"property\":\"Initialized\"}' 2>&1 | head -3" % (o,m), t=20)[0]
        st = out.strip().replace("\n"," | ")
        if st and "Method not found" not in st and "Not found" not in st and "Command failed" not in st:
            print("%s.%s => %s" % (o,m,st[:160])); break

print("\n== [4] amx-cli real syntax + DM get ==")
print(R("/opt/mtkmesh/island/usr/bin/amx-cli help 2>&1 | head -18 || /opt/mtkmesh/island/usr/bin/amx-cli -h 2>&1 | head -18; "
        "pkill -9 -f amx-cli 2>/dev/null; echo ---", t=40)[0])
LD = "export LD_LIBRARY_PATH=/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib"
for form in (
    "amx-cli get WiFi.Initialized",
    "amx-cli get X_PRPLWARE-COM_WiFiController",
    "amx-cli -s get X_PRPLWARE-COM_WiFiController",
):
    out = R(LD + "; timeout 20 /opt/mtkmesh/island/usr/bin/" + form + " 2>&1 | head -8; pkill -9 -f amx-cli 2>/dev/null", t=40)[0]
    print(">>", form, "\n  ", out.strip().replace("\n"," | ")[:300])

print("\n== [5] WLD Initialized getter resolvability ==")
print(R("sed -n '1,40p' /etc/amx/wld/wld_definitions.odl", t=40)[0])
print(R("grep -an 'Initialized' /etc/amx/wld/wld.lua 2>/dev/null | head; echo ---wld-set-init---; "
        "grep -an 'set Initialized\\|Initialized =\\|Initialized=' /etc/amx/wld/wld.lua 2>/dev/null | head", t=40)[0])

print("\n== [6] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-DMGET (proxy object + working GET = names the exact gl-mesh-client bridge gap; empty = hub/usp service gap)")
b.close()
