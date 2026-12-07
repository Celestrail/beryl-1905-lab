"""Option-2 recon, bounded + read-only.
A) locate i1905d's runtime files (files/mesh_shared/i1905d.lua) - embedded or on-disk
B) grep its probe/event dispatch logic (what reaches gl-mesh as a 'probe'?)
C) where does gl-mesh subscribe for probes (ubus/amx event name)
D) cntr_vies persistence + live onbd_code
"""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=35):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== A) i1905d runtime files ==")
print(bsh("ls -la /files/ 2>/dev/null | head -8; ls -la /files/mesh_shared/ 2>/dev/null | head -20"))
print(bsh("find / -maxdepth 4 -name 'mesh_shared' -o -maxdepth 4 -name 'i1905d.lua' 2>/dev/null | head -8"))
print("-- is /usr/sbin/i1905d a self-extracting bundle? check size + eco magic --")
print(bsh("ls -la /usr/sbin/i1905d; head -c 16 /usr/sbin/i1905d | od -A x -t x1 | head -2"))
print("-- running i1905d: maps (is it unpacked anywhere at runtime?) --")
print(bsh("P=$(pidof i1905d | awk '{print $1}'); grep -aE '\\.lua|/files|mesh_shared' /proc/$P/maps 2>/dev/null | awk '{print $6}' | sort -u | head -20"))

print("\n== B) i1905d probe dispatch (if lua found) ==")
print(bsh("for f in $(find /files /tmp /var -maxdepth 4 -name 'i1905d.lua' 2>/dev/null | head -3); do echo \"### $f\"; grep -aniE 'probe|SEARCH|AP_AUTOCONFIG|event|notify|gl-mesh|uds|broker' \"$f\" 2>/dev/null | head -40; done"))

print("\n== C) gl-mesh binary: probe subscription strings ==")
print(bsh("strings /usr/sbin/gl-mesh 2>/dev/null | grep -aiE 'probe|AP_AUTOCONFIG|SEARCH|onbd_event|X_PRPLWARE' | sort -u | head -25"))
print("-- amx paths gl-mesh subscribes (from earlier log: X_PRPLWARE-COM_Agent.Info) --")
print(bsh("strings /usr/sbin/gl-mesh 2>/dev/null | grep -aE 'X_PRPLWARE|X_GL|probe' | sort -u | head -20"))

print("\n== D) cntr_vies persistence + live code ==")
print(bsh("ls -la /tmp/gl-mesh* /tmp/_mesh* /var/state/gl-mesh* 2>/dev/null | head -10"))
print(bsh("for f in /tmp/_meshls.txt /tmp/gl-mesh*; do [ -e \"$f\" ] && echo \"### $f\" && grep -aoE '[0-9a-f]{64}' \"$f\" 2>/dev/null | head -3; done"))
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain|onbd_scan' | head -5"))

b.close()
print("\nDONE")
