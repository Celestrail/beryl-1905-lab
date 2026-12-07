"""A) parse glinet_images.json -> MT3000 official firmware URL (+ download).
   B) on Beryl: unpack gl-sdk5-mesh + prplmesh package file lists, check Lua source vs bytecode,
      capture WHY gl.mesh.preconfig require failed (the error was swallowed),
      and list on-disk preconfig/config state the gate reads."""
import os, sys, json, re
sys.path.insert(0, os.getcwd())

print("== [A] MT3000 firmware entries in images.json ==")
txt = open("glinet_images.json", encoding="utf-8").read()
s = json.loads(txt)
hits = []
def walk(o, path=""):
    if isinstance(o, dict):
        for k,v in o.items(): walk(v, path+"/"+str(k))
    elif isinstance(o, list):
        for i,v in enumerate(o): walk(v, path+"/%d"%i)
    else:
        st = str(o)
        if re.search(r'MT3000', st, re.I) or re.search(r'mt3000', st, re.I):
            hits.append((path, st[:300]))
walk(s)
if not hits:
    # maybe keyed by model code
    print("no MT3000 string; top-level keys:", list(s.keys())[:30] if isinstance(s,dict) else "list len %d"%len(s))
    print("sample:", json.dumps(s)[:800])
else:
    for p, v in hits[:12]:
        print("HIT %s = %s" % (p, v))
    # print the parent dict of first hit for URL context
    raw = txt
    m = re.search(r'.{0,200}MT3000.{0,400}', raw, re.I)
    if m: print("\ncontext:", m.group(0).replace("\\n"," "))

# B) Beryl side
from beryl_ssh import BerylSSH
b = BerylSSH()
def bsh(cmd, t=60):
    rc,out,err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("\n== [B1] package file lists (what ships where) ==")
print(bsh("echo '--- gl-sdk5-mesh files ---'; grep -aiE '\\.lua|i1905d|gl-mesh' /usr/lib/opkg/info/gl-sdk5-mesh.list 2>/dev/null | head -30; "
          "echo '--- prplmesh pkg files ---'; ls /usr/lib/opkg/info/ | grep -ai prplmesh; "
          "grep -aiE 'i1905d|lua' /usr/lib/opkg/info/prplmesh*.list 2>/dev/null | head -15; "
          "echo '--- prplmesh version/origin ---'; opkg show prplmesh 2>/dev/null | head -8", t=50))

print("\n== [B2] WHY did gl.mesh.preconfig require fail (capture the error) ==")
LUA = r"""
local ok, err = pcall(require, "gl.mesh.preconfig")
io.write("require ok="..tostring(ok).." err="..tostring(err).."\n")
-- list all gl/mesh modules on disk + their format
local d = "/usr/local/lib/lua/5.4/gl/mesh/"
local files = {}
for line in io.lines("/tmp/_meshls.txt") do files[#files+1] = line end
"""
bsh("ls /usr/local/lib/lua/5.4/gl/mesh/ > /tmp/_meshls.txt 2>/dev/null")
print(bsh("ls -la /usr/local/lib/lua/5.4/gl/mesh/ 2>/dev/null | head -40", t=25))
print(bsh("cat > /tmp/_pre2.lua <<'AGNEOF'\n"
          "local ok, err = pcall(require, 'gl.mesh.preconfig')\n"
          "io.write('preconfig require ok='..tostring(ok)..'\nerr='..tostring(err)..'\n')\n"
          "if ok then io.write('keys loaded\\n') end\n"
          "AGNEOF\n/usr/bin/eco /tmp/_pre2.lua 2>&1 | head -10; rm -f /tmp/_pre2.lua", t=45))

print("== [B3] on-disk preconfig / factory-mac state the gate reads ==")
print(bsh("echo '--- /etc/glinet ---'; ls -la /etc/glinet/ 2>/dev/null | head; "
          "echo '--- grep preconfig/factory in /etc ---'; grep -rliE 'preconfig|factory_mac' /etc/ 2>/dev/null | head; "
          "echo '--- lfactory read_gl_sn / partner ---'; ls -la /etc/amx/device-info/ 2>/dev/null", t=40))
b.close()
print("DONE")
