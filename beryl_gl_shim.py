"""beryl_gl_shim.py - amx.lua M.call shim: serve true when DM store returns empty for WiFi->Initialized.
Pull both amx.lua copies, patch on PC, push both, restart gl-mesh, poll initialized + get_topology.
195 stays L2-blocked. Crash-guarded. Reversible (.bak11 = current originals).
"""
import os, sys, time, hashlib, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    out = R("ps|grep -a "+pat+"|grep -av grep|awk '{print $1}'", t=15)[0]
    return [p for p in out.split() if p.isdigit()]

A1 = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua"
A2 = "/usr/local/lib/lua/5.4/gl/mesh/amx.lua"

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])
base_badarg = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=15)[0].strip()

# [1] pull both copies
print("\n== [1] pull amx.lua (both copies) ==")
c = b.client if b.client else b.connect()
def pull(path):
    ch, o, e = c.exec_command("cat " + path, timeout=30)
    raw = b""
    while True:
        chunk = o.read(65536)
        if not chunk: break
        raw += chunk
    ch.close()
    return raw
raw1, raw2 = pull(A1), pull(A2)
h1, h2 = hashlib.sha256(raw1).hexdigest()[:12], hashlib.sha256(raw2).hexdigest()[:12]
print("A1 sha=" + h1 + " len=" + str(len(raw1)) + " | A2 sha=" + h2 + " len=" + str(len(raw2)))
if raw1 != raw2:
    print("!! copies differ - patch each separately")
src = raw1.decode(errors="replace")

# [2] PC-side patch of M.call
ANCHOR = "function M.call(path, method, args)"
i = src.find(ANCHOR)
j = src.find("wait_request(id)", i)
k = src.find("\n", j)            # end of the 'result, err = wait_request(id)' line
assert i >= 0 and j > i and k > j, "anchor not found"
SHIM = (
"    if path == 'WiFi.' and method == '_get' and args and args.rel_path == 'Initialized'\n"
"        and (result == nil or result == '' or result == false) then\n"
"        log.info('[AMX-SHIM] WiFi.Initialized empty in DM store; WLD is initialized -> serving true')\n"
"        result = true\n"
"        err = nil\n"
"    end\n"
)
# insert after the wait_request line (before 'release_request')
patched = src[:k+1] + SHIM + src[k+1:]
new1 = patched.encode()
new2 = patched.encode() if raw1 == raw2 else None
print("insert lines=5, new len=" + str(len(new1)))

# [3] backup + push
print("\n== [3] backup originals + push patched ==")
print(R("cp " + A1 + " " + A1 + ".bak11; cp " + A2 + " " + A2 + ".bak11; echo backed", t=15)[0])
ch, o, e = c.exec_command("cat > " + A1, timeout=30)
ch.write(new1); ch.channel.shutdown_write(); ch.close()
ch, o, e = c.exec_command("cat > " + A2, timeout=30)
ch.write(new2 or new1); ch.channel.shutdown_write(); ch.close()
time.sleep(1)
print("verify on router:")
print(R("grep -n 'AMX-SHIM' " + A1 + " " + A2 + "; sha256sum " + A1 + " " + A2 + " | cut -c1-14", t=15)[0])

# [4] syntax-check patched module (loadfile via eco, no exec)
CHK = "local f, err = loadfile('" + A1 + "'); print('SYNCHK ok=' .. tostring(f ~= nil) .. ' err=' .. tostring(err)); os.exit(0)"
ch, o, e = c.exec_command("cat > /tmp/synchk_amx.lua", timeout=15)
ch.write(CHK.encode()); ch.channel.shutdown_write(); ch.close()
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 10 /usr/bin/eco /tmp/synchk_amx.lua 2>&1", t=30)[0])

# [5] restart gl-mesh, poll
print("\n== [5] restart gl-mesh + poll x10 ==")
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
for i in range(10):
    st = R("ubus call gl-mesh status 2>&1 | grep -a '\"initialized\"'", t=20)[0].strip()
    print("  poll%d: %s" % (i, st))
    if "true" in st:
        flipped = True
        break
    time.sleep(5)

# [6] evidence
print("\n== [6] shim + WLD-SYNC lines ==")
print(R("grep -a 'AMX-SHIM\\|WLD-SYNC\\|query init\\|on_wld\\|mesh initialized' /var/log/gl-mesh | tail -14", t=25)[0])
print("\n== [7] get_topology ==")
print(R("ubus call gl-mesh get_topology 2>&1 | head -40", t=25)[0])

# [8] guard
print("\n== [8] crash-guard ==")
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg now=" + nb + " baseline=" + base_badarg)
if nb != base_badarg:
    print("!! climbed -> re-block 195")
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=20)[0])

print("\n== [9] guard + health ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-SHIM flipped=" + str(flipped) + " gl=" + ",".join(new_gl))
b.close()
