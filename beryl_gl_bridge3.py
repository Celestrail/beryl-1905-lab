"""beryl_gl_bridge3.py - The bridge dofile sits AFTER the gl-mesh entry in boot_glmesh.lua, and the
gl-mesh entry BLOCKS (long-running daemon) -> the bridge never executed (zero WLD-BRIDGE log lines).
Fix: put pcall(dofile wld_bridge.lua) BEFORE the gl-mesh entry. Re-push launcher, syntax-check,
restart gl-mesh, poll, dump WLD-BRIDGE lines (they now carry the REAL round-trip values of
WiFi.Initialized + Device.1.Initialized set/read). 195 stays L2-blocked.
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    out = R("ps|grep -a "+pat+"|grep -av grep|awk '{print $1}'", t=15)[0]
    return [p for p in out.split() if p.isdigit()]

BOOT = "/opt/mtkmesh/boot_glmesh.lua"

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

NEW_BOOT = (
"package.path=\"/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;\"..package.path; "
"package.cpath=\"/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?/init.so;\"..package.cpath; "
"pcall(dofile,\"/opt/mtkmesh/wld_bridge.lua\"); "
"local ok,e=pcall(dofile,\"/opt/mtkmesh/island/usr/sbin/gl-mesh\")\n"
"print(\"[GL] dofile:\",ok,(not ok and (\"ERR:\"..tostring(e):sub(1,300))) or \"\")\n"
)
c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > " + BOOT, timeout=20)
s.write(NEW_BOOT.encode()); s.flush(); s.channel.shutdown_write()
time.sleep(1)
print("\n== [1] new launcher ==")
print(R("cat " + BOOT, t=15)[0])

print("\n== [2] syntax-check launcher + bridge (loadfile, no exec) ==")
CHK = "local f = loadfile('" + BOOT + "'); print('SYNCHK-boot ok='..tostring(f~=nil)); "
CHK += "f = loadfile('/opt/mtkmesh/wld_bridge.lua'); print('SYNCHK-bridge ok='..tostring(f~=nil)); os.exit(0)"
s2, o2, e2 = c.exec_command("cat > /tmp/synchk2.lua", timeout=15)
s2.write(CHK.encode()); s2.flush(); s2.channel.shutdown_write()
print(R("cd /opt/mtkmesh && LD_LIBRARY_PATH='/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib' timeout 10 /usr/bin/eco /tmp/synchk2.lua 2>&1", t=30)[0])

print("\n== [3] restart gl-mesh ==")
cur = pids("boot_glmesh")
if cur:
    print(R("kill " + " ".join(cur) + " 2>&1; echo killed", t=15)[0])
time.sleep(4)
ch, o, e = c.exec_command("cd /opt/mtkmesh && setsid sh /opt/mtkmesh/run-glmesh.sh </dev/null >/tmp/gl-mesh-start.log 2>&1", timeout=15)
time.sleep(3); ch.close()
time.sleep(5)
new_gl = pids("boot_glmesh")
print("new-gl=" + ",".join(new_gl))
print(R("cat /tmp/gl-mesh-start.log 2>&1 | head -6", t=15)[0])

print("\n== [4] poll x10 @6s (bridge timers at 5/10/15/20s) ==")
flipped = False
for i in range(10):
    st = R("ubus call gl-mesh status 2>&1 | grep -a '\"initialized\"'", t=20)[0].strip()
    print("  poll%d: %s" % (i, st))
    if "true" in st:
        flipped = True
        break
    time.sleep(6)

print("\n== [5] WLD-BRIDGE lines (real round-trip values) ==")
print(R("grep -a 'WLD-BRIDGE' /var/log/gl-mesh | tail -16", t=25)[0])
print("\n== [6] gl-mesh raw tail ==")
print(R("tail -14 /var/log/gl-mesh", t=20)[0])

print("\n== [7] get_topology ==")
print(R("ubus call gl-mesh get_topology 2>&1 | head -40", t=25)[0])

print("\n== [8] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-BRIDGE3 flipped=" + str(flipped) + " gl=" + ",".join(new_gl))
b.close()
