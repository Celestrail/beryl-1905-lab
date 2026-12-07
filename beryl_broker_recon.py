"""READ-ONLY recon of the gl-mesh crash site before the firmware-route patch.
[1] service state: ubus object, init.d, procd, recent log lines, crash count
[2] locate broker.lua / mesh_core.lua (package dir + runtime dir + any /tmp unpack)
[3] print the crash region: broker.lua ~120-170, mesh_core.lua ~470-505, all ffi.copy sites
[4] how gl-mesh starts (init.d script) -> know if lua files are unpacked at boot
[5] /overlay size + where usr/lib files live (can a patched broker.lua persist?)"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def bsh1(cmd, t=60):
    for k in range(3):
        try:
            b = BerylSSH(); rc, o, e = b.run(cmd, timeout=t); b.close()
            return (o or "").strip()
        except Exception:
            time.sleep(2)
    return "(ssh x3)"

print("== [1] service state ==")
print(bsh1("echo UBUS:; ubus list 2>/dev/null | grep -i 'gl-mesh'; echo INIT_ENABLED:; /etc/init.d/gl-mesh enabled 2>&1; echo GLMESH_LOG_TAIL:; tail -12 /var/log/gl-mesh 2>/dev/null; echo CRASH_COUNT:; grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null; echo MSGS:; grep -aiE 'gl-mesh|eco' /var/log/messages 2>/dev/null | tail -8"))

print("\n== [2] locate the lua scripts ==")
print(bsh1("find /usr /etc -xdev -name 'broker.lua' 2>/dev/null; find /usr /etc -xdev -name 'mesh_core.lua' 2>/dev/null; echo '--- runtime/tmp copies ---'; find /tmp /var /root -xdev -name 'broker.lua' 2>/dev/null | head; find /tmp /var -xdev -name 'mesh_core.lua' 2>/dev/null | head"))

print("\n== [3] crash region ==")
BL = bsh1("find /usr -xdev -name 'broker.lua' 2>/dev/null | head -1")
MC = bsh1("find /usr -xdev -name 'mesh_core.lua' 2>/dev/null | head -1")
print("broker.lua at:", BL, "| mesh_core.lua at:", MC)
if BL:
    print("-- broker.lua 115-175 --")
    print(bsh1("sed -n '115,175p' %s" % BL))
    print("-- all ffi.copy sites in broker.lua --")
    print(bsh1("grep -an 'ffi.copy' %s" % BL))
if MC:
    print("-- mesh_core.lua 465-510 --")
    print(bsh1("sed -n '465,510p' %s" % MC))

print("\n== [4] how gl-mesh starts ==")
print(bsh1("cat /etc/init.d/gl-mesh 2>/dev/null | head -60"))
print("mesh_shared dir:")
print(bsh1("ls /usr/lib/gl/mesh/files/mesh_shared/ 2>/dev/null | head -30; ls /usr/lib/gl/ 2>/dev/null"))

print("\n== [5] overlay persistence ==")
print(bsh1("df -h | grep -E 'overlay|overlay-|ubifs|jffs2|rootfs'; mount | grep -i overlay | head -3; echo '--- is broker.lua on lower squashfs? ---'; touch %s.test 2>/dev/null; ls -la /overlay/upper/usr/lib/gl/mesh/ 2>/dev/null | head -5; echo OVERLAY_USRLIB:; ls /overlay/upper/usr/lib/ 2>/dev/null | head -10; rm -f /overlay/upper/usr/lib/gl/mesh/broker.lua.test 2>/dev/null; ls /usr/lib/gl/mesh/broker.lua.test 2>/dev/null && echo 'test file visible via merged view = copy-up works'" % BL))
print("\nDONE-RECON")
