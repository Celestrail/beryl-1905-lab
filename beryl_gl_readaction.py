"""beryl_gl_readaction.py - ODL inline read-action: Initialized returns true.
 [1] pull current ODL -> PC; replace the Initialized line with inline <!LUA> read-action; push back
 [2] restore boot_wld.lua vanilla; restart WLD; ODL health = COM objects appear
 [3] standalone amx.get('WiFi.','Initialized') -> expect true
 [4] restart gl-mesh; poll initialized x12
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

# [1] pull current ODL, build read-action version, push back
print("\n== [1] ODL: pull + inline read-action ==")
c = b.client if b.client else b.connect()
# pull via exec cat
ch, o, e = c.exec_command("cat " + WDEF, timeout=20)
raw = b""
while True:
    chunk = o.read(65536)
    if not chunk: break
    raw += chunk
ch.close()
cur = raw.decode(errors="replace")
print("current ODL (line 5 area):")
for i, l in enumerate(cur.splitlines()[:8], 1):
    print("  %d| %s" % (i, l))

# Build replacement: take original island structure, set Initialized to a read-action block
# Replace whatever the Initialized line currently is with the inline read-action block.
import re
BLOCK = (
"%read-only bool Initialized {\n"
"            on action read <!LUA: function(object)\n"
"                return true\n"
"            end !>;\n"
"        }"
)
# Remove any existing <!LUA function read_wld_initialized or previous block I may have appended at end
lines = cur.splitlines()
# drop a trailing <!LUA..!> read_wld_initialized block if present (from odlaction3 attempt, if any)
out_lines = []
i = 0
while i < len(lines):
    ln = lines[i]
    if "<!LUA" in ln and "read_wld_initialized" in "\n".join(lines[i:min(i+5, len(lines))]):
        # skip until the matching '!>'
        j = i
        while j < len(lines) and "!>" not in lines[j]:
            j += 1
        i = j + 1
        continue
    out_lines.append(ln)
    i += 1
out2 = "\n".join(out_lines)
if out2 and not out2.endswith("\n"):
    out2 += "\n"
cur2 = out2

# Replace the Initialized line (any form) with the block
new_content = re.sub(r'\n[ \t]*(%read-only )?bool Initialized[^\n]*', "\n" + BLOCK, cur2, count=1)
if new_content == cur2:
    # fallback: it may be on same line structure; insert after 'object WiFi {'
    new_content = re.sub(r'(%persistent object WiFi \{)', r'\1\n' + BLOCK, cur2, count=1)

new_bytes = new_content.encode()
sha = hashlib.sha256(new_bytes).hexdigest()[:16]
print("new ODL sha16=" + sha + " len=" + str(len(new_bytes)))
print("--- new ODL (head) ---")
print(new_content[:300])

# backup live + push
print(R("cp " + WDEF + " " + WDEF + ".bak10; echo backed-live", t=15)[0])
ch2, o2, e2 = c.exec_command("cat > " + WDEF, timeout=20)
ch2.sendall(new_bytes) if hasattr(ch2, "sendall") else ch2.write(new_bytes)
ch2.channel.shutdown_write()
ch2.close()
time.sleep(1)
print("verify on router (head + sha):")
print(R("head -12 " + WDEF + "; echo ---; wc -c " + WDEF, t=15)[0])

# [2] restore vanilla boot_wld + restart WLD + ODL health
print("\n== [2] boot_wld vanilla + restart WLD ==")
print(R("cp " + BOOTW + ".bak7 " + BOOTW + " 2>/dev/null; echo bootw-vanilla", t=15)[0])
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
print("ODL health: new syntax-error lines after this restart? (tail wldsup):")
print(R("tail -6 /var/log/gl-wldsup.log 2>/dev/null", t=15)[0])
print("read-action resolved? (no 'No function implementation found for Initialized' desired):")
print(R("grep -ai 'Initialized\\|read_wld\\|action_read' /var/log/gl-wldsup.log 2>/dev/null | tail -4", t=15)[0])

# [3] standalone GET
TEST = r"""
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?.so;"..package.cpath
local amx = require 'gl.mesh.amx'
local eco = require 'eco'
eco.run(function()
  local ok, v, err = pcall(function() local r, ee = amx.get('WiFi.', 'Initialized') return r, ee end)
  print('[V] WiFi.Initialized pcall=' .. tostring(ok) .. ' valtype=' .. type(v) .. ' VAL=[' .. tostring(v) .. '] err=' .. tostring(err))
  os.exit(0)
end)
"""
s, o, e = c.exec_command("cat > /tmp/valchk5.lua", timeout=15)
s.write(TEST.encode()); s.flush(); s.channel.shutdown_write()
print("\n== [3] standalone GET WiFi.Initialized (expect true) ==")
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 12 /usr/bin/eco /tmp/valchk5.lua 2>&1 | head -4", t=30)[0])

# [4] restart gl-mesh, poll
print("\n== [4] restart gl-mesh + poll x12 ==")
cur = pids("boot_glmesh")
if cur:
    print(R("kill " + " ".join(cur) + " 2>&1; echo killed-gl", t=15)[0])
time.sleep(4)
ch3, o3, e3 = c.exec_command("cd /opt/mtkmesh && setsid sh /opt/mtkmesh/run-glmesh.sh </dev/null >/tmp/gl-mesh-start.log 2>&1", timeout=15)
time.sleep(3); ch3.close()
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

# [5] evidence + guard
print("\n== [5] WLD-SYNC + get_topology + guard ==")
print(R("grep -a 'WLD-SYNC\\|on_wld\\|query init\\|mesh initialized\\|AMX] connected' /var/log/gl-mesh | tail -8", t=25)[0])
print(R("ubus call gl-mesh get_topology 2>&1 | head -40", t=25)[0])
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg=" + nb)
if nb != "0":
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=20)[0])

print("\n== [6] guard + health ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-READACTION flipped=" + str(flipped) + " com_ok=" + str(com_ok) + " gl=" + ",".join(new_gl) + " wld=" + ",".join(new_wld))
b.close()
