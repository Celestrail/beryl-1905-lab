"""Read-only: find where write_gl_encrypted_macs persists (MTD/file/uci),
check ubus objects for a sanctioned get_info view. Bounded commands only."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=25):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] libgl-utils.so: find it + write-path strings ==")
print(bsh("find /usr -name 'libgl-utils*' 2>/dev/null | head -5"))
print(bsh("for f in $(find /usr -name 'libgl-utils*' 2>/dev/null | head -2); do echo \"### $f\"; strings $f | grep -aiE 'encrypt|/dev/|/tmp/|/var/|/etc/|/sys/|mtd|nvmem|\\.conf|\\.dat|\\.bin|factory' | sort -u | head -60; done"))

print("\n== [2] gl-mesh binary: embedded preconfig module? ==")
print(bsh("strings /usr/sbin/gl-mesh 2>/dev/null | grep -aiE 'preconfig|encrypted_macs|mesh_preconfig|direct_candidate' | head -20"))

print("\n== [3] ubus objects (mesh / gl) ==")
print(bsh("ubus list 2>/dev/null | head -40"))

print("\n== [4] ubus methods on mesh-ish objects ==")
for obj in ("gl-mesh", "mesh", "meshd", "gl.mesh", "onbd", "i1905d"):
    r = bsh("ubus -v list %s 2>/dev/null | head -25" % obj)
    if r:
        print("### %s:" % obj)
        print(r)

b.close()
print("\nDONE")
