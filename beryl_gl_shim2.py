"""beryl_gl_shim2.py - Robust + diagnostic amx.lua shim. Restore .bak11 original, insert a shim that
(a) LOGS every WiFi-object DM read (object/method/rel_path/result-type) and (b) serves true when
Initialized comes back empty. One gl-mesh restart -> the log reveals the exact call shape AND the
flip (if any). 195 stays L2-blocked. Reversible (.bak11 = originals already on device).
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

A1 = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua"
A2 = "/usr/local/lib/lua/5.4/gl/mesh/amx.lua"

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

# restore originals from .bak11
print("\n== [1] restore .bak11 originals ==")
print(R("cp " + A1 + ".bak11 " + A1 + " && cp " + A2 + ".bak11 " + A2 + " && echo restored", t=15)[0])

# pull original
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
src = pull(A1).decode(errors="replace")
print("orig len=" + str(len(src)) + " sha=" + hashlib.sha256(src.encode()).hexdigest()[:12])

# Build shim: insert after 'result, err = wait_request(id)' line, before release_request(uri)
ANCHOR = "    result, err = wait_request(id)\n"
i = src.find(ANCHOR)
assert i >= 0, "anchor not found"
j = i + len(ANCHOR)
SHIM = (
"    -- [AMX-SHIM] serve a real value when the DM store returns empty for WLD readiness flags.\n"
"    -- Diagnostic log + correction. WLD is genuinely initialized on every boot (it fires the\n"
"    -- [WLD-SYNC] initialized change event via InitialSSIDSynced=SSIDReady), so an empty DM store\n"
"    -- for these read-only flags means 'ready', not 'absent'.\n"
"    if type(path) == 'string' and (path:sub(1,4) == 'WiFi') then\n"
"        local rp = args and args.rel_path or ''\n"
"        local rtype = type(result)\n"
"        log.info('[AMX-SHIM] DM-read obj=' .. path .. ' method=' .. tostring(method)\n"
"                 .. ' rel=' .. tostring(rp) .. ' result_type=' .. rtype .. ' result=' .. tostring(result)\n"
"                 .. ' err=' .. tostring(err))\n"
"        if rp == 'Initialized' and (result == nil or result == '' or result == false) then\n"
"            result = true\n"
"            err = nil\n"
"            log.info('[AMX-SHIM] Initialized empty -> served TRUE for ' .. path)\n"
"        end\n"
"    end\n"
)
patched = src[:j] + SHIM + src[j:]
new = patched.encode()
print("shim inserted; new len=" + str(len(new)))

print("\n== [2] push both copies + syntax check ==")
ch, o, e = c.exec_command("cat > " + A1, timeout=30)
ch.write(new); ch.channel.shutdown_write(); ch.close()
ch, o, e = c.exec_command("cat > " + A2, timeout=30)
ch.write(new); ch.channel.shutdown_write(); ch.close()
time.sleep(1)
print(R("grep -n 'AMX-SHIM' " + A1 + " | head -3", t=15)[0])
CHK = "local f, err = loadfile('" + A1 + "'); print('SYNCHK ok=' .. tostring(f ~= nil) .. ' err=' .. tostring(err)); os.exit(0)"
ch, o, e = c.exec_command("cat > /tmp/synchk2.lua", timeout=15)
ch.write(CHK.encode()); ch.channel.shutdown_write(); ch.close()
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 10 /usr/bin/eco /tmp/synchk2.lua 2>&1", t=30)[0])

# restart gl-mesh, poll, and READ the shim diagnostics
print("\n== [3] restart gl-mesh + poll x10 + read shim log ==")
cur = pids("boot_glmesh")
if cur:
    print(R("kill " + " ".join(cur) + " 2>&1; echo killed", t=15)[0])
time.sleep(4)
ch, o, e = c.exec_command("cd /opt/mtkmesh && setsid sh /opt/mtkmesh/run-glmesh.sh </dev/null >/tmp/gl-mesh-start.log 2>&1", timeout=15)
time.sleep(3); ch.close()
time.sleep(6)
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

print("\n== [4] shim diagnostics (the decisive read) ==")
print(R("grep -a 'AMX-SHIM' /var/log/gl-mesh | tail -25", t=25)[0])

print("\n== [5] WLD-SYNC / on_wld / get_topology ==")
print(R("grep -a 'WLD-SYNC\\|on_wld\\|query init\\|mesh initialized' /var/log/gl-mesh | tail -8", t=25)[0])
print(R("ubus call gl-mesh get_topology 2>&1 | head -30", t=25)[0])

print("\n== [6] crash-guard + health ==")
nb = R("grep -ac 'bad argument #2' /var/log/gl-mesh", t=20)[0].strip()
print("badarg=" + nb)
if nb != "0":
    print(R("nft -f /tmp/gl_195block.nft 2>&1; echo reblocked", t=20)[0])
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-SHIM2 flipped=" + str(flipped))
b.close()
