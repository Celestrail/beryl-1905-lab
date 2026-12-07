"""beryl_gl_odlinline.py - ODL INLINE read-action: Initialized returns true via embedded <!LUA> block.
Unlike the earlier NAMED-function attempt ('No function implementation found using auto'), an inline
<!LUA ... !> getter is self-contained and should resolve. Test parse + value, keep WLD alive.
 [1] backup live ODL, rewrite Initialized to inline read-action, restore boot_wld.lua vanilla
 [2] restart WLD; verify ODL parse (COM objects present, no syntax error, no 'No function impl' for Initialized)
 [3] standalone amx.get('WiFi.','Initialized') -> expect true
 [4] if value works: restart gl-mesh + poll (the catch-up GET now reads true)
 [5] get_topology + WLD-SYNC + crash-guard + guard
"""
import os, sys, time, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    out = R("ps|grep -a "+pat+"|grep -av grep|awk '{print $1}'", t=15)[0]
    return [p for p in out.split() if p.isdigit()]

WDEF = "/etc/amx/wld/wld_definitions.odl"
BOOTW = "/opt/mtkmesh/boot_wld.lua"

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

# [1] pull original from island (known-good baseline), write inline read-action version
c = b.client if b.client else b.connect()
def pull(path):
    ch, o, e = c.exec_command("cat " + path, timeout=30)
    raw = b""
    while True:
        ck = o.read(65536)
        if not ck: break
        raw += ck
    ch.close()
    return raw
orig = pull("/opt/mtkmesh/island/etc/amx/wld/wld_definitions.odl").decode(errors="replace")
print("stock ODL line5: " + [l for l in orig.splitlines() if 'Initialized' in l][0].strip())

# Build inline read-action version of the stock ODL
new = orig.replace(
    "%read-only bool Initialized;",
    "%read-only bool Initialized {\n"
    "            on action read <!LUA: function(object)\n"
    "                return true\n"
    "            end !>;\n"
    "        }"
)
if "%read-only bool Initialized {" not in new:
    # fallback: bare line form without block
    new = orig.replace(
        "%read-only bool Initialized;",
        "bool Initialized = true { on action read <!LUA: function(object)\n return true\n end !>; }"
    )
newb = new.encode()
print("new ODL Initialized block:\n" + "\n".join(l for l in new.splitlines() if 'Initialized' in l or 'read_wld' in l or '<!LUA' in l.lower() or 'return true' in l))
print("new len=" + str(len(newb)))

print("\n== [1] backup live ODL + push inline-read-action version + restore vanilla boot_wld ==")
print(R("cp " + WDEF + " " + WDEF + ".bak12; echo backed-live", t=15)[0])
ch, o, e = c.exec_command("cat > " + WDEF, timeout=20)
ch.write(newb); ch.channel.shutdown_write(); ch.close()
print(R("cp " + BOOTW + ".bak7 " + BOOTW + " 2>/dev/null; echo bootw-vanilla", t=15)[0])
print("verify router ODL (head):")
print(R("head -14 " + WDEF, t=15)[0])

# [2] restart WLD, ODL parse health
print("\n== [2] restart WLD + ODL parse ==")
old_wld = pids("boot_wld")
if old_wld:
    print(R("kill " + " ".join(old_wld) + " 2>&1; echo killed-wld", t=15)[0])
time.sleep(14)
new_wld = pids("boot_wld")
print("new-wld=" + ",".join(new_wld))
com_ok = False
for i in range(8):
    ct = R("ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'", t=15)[0].strip()
    print("  check%d: COM=%s" % (i, ct or "0"))
    if ct and int(ct) > 0:
        com_ok = True
        break
    time.sleep(5)
print("ODL parse result:")
print(R("tail -8 /var/log/gl-wldsup.log; echo ---init-event---; grep -a 'initialized change event sent' /var/log/gl-mesh-wld | tail -2", t=20)[0])

# [3] standalone value check
TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local amx = require 'gl.mesh.amx'
local eco = require 'eco'
eco.run(function()
  local ok, v, err = pcall(function() local r, ee = amx.get('WiFi.', 'Initialized') return r, ee end)
  print('[V] WiFi.Initialized pcall=' .. tostring(ok) .. ' valtype=' .. type(v) .. ' VAL=[' .. tostring(v) .. '] err=' .. tostring(err))
  local ok2, v2, err2 = pcall(function() local r, ee = amx.get('WiFi.', 'SSIDReady') return r, ee end)
  print('[V] WiFi.SSIDReady pcall=' .. tostring(ok2) .. ' val=[' .. tostring(v2) .. '] err=' .. tostring(err2))
  os.exit(0)
end)
"""
s, o, e = c.exec_command("cat > /tmp/valchk6.lua", timeout=15)
s.write(TEST.encode()); s.flush(); s.channel.shutdown_write()
print("\n== [3] standalone value check (expect Initialized=true) ==")
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 12 /usr/bin/eco /tmp/valchk6.lua 2>&1 | head -4", t=30)[0])

val_ok = "true" in (R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 12 /usr/bin/eco /tmp/valchk6.lua 2>&1 | grep -a VAL=", t=30)[0])
print("value_ok=" + str(val_ok))

# [4] restart gl-mesh, poll
print("\n== [4] restart gl-mesh + poll x12 ==")
cur = pids("boot_glmesh")
if cur:
    print(R("kill " + " ".join(cur) + " 2>&1; echo killed-gl", t=15)[0])
time.sleep(4)
ch, o, e = c.exec_command("cd /opt/mtkmesh && setsid sh /opt/mtkmesh/run-glmesh.sh </dev/null >/tmp/gl-mesh-start.log 2>&1", timeout=15)
time.sleep(3); ch.close()
time.sleep(5)
new_gl = pids("boot_glmesh")
print("new-gl=" + ",".join(new_gl))
flipped = False
for i in range(12):
    st = R("ubus call gl-mesh status 2>&1 | grep -a '\"initialized\"'", t=20)[0].strip()
    print("  poll%d: %s" % (i, st))
    if "true" in st:
        flipped = True
        break
    time.sleep(5)

# [5] evidence
print("\n== [5] WLD-SYNC + get_topology + guard ==")
print(R("grep -a 'WLD-SYNC\\|on_wld\\|query init\\|mesh initialized\\|AMX] connected' /var/log/gl-mesh | tail -10", t=25)[0])
print(R("ubus call gl-mesh get_topology 2>&1 | head -40", t=25)[0])
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg=" + nb)
if nb != "0":
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=20)[0])

print("\n== [6] guard + health ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-ODLINLINE flipped=" + str(flipped) + " value_ok=" + str(val_ok) + " com_ok=" + str(com_ok))
b.close()
