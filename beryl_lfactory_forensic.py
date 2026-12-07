"""Read-only forensic: where does gl.mesh.preconfig (dotted) resolve, and where does
its `lfactory` store live? NO writes this pass."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=40):
    rc, out, err = b.run(cmd, timeout=t)
    return (out or "").strip()

print("== [1] locate lfactory module ==")
print(bsh("find / -xdev \\( -name 'lfactory*' -o -name '*lfactory*' \\) 2>/dev/null | head -20"))

print("\n== [2] lfactory.so strings (store paths / keys) ==")
print(bsh("for f in $(find / -xdev -name 'lfactory.so' 2>/dev/null | head -3); do echo \"### $f\"; ls -la $f; opkg search $f 2>/dev/null | head -2; strings $f | grep -aiE '/proc/|/tmp/|/var/|/etc/|/sys/|factory|encrypt|mac|key|iv|\\.bin|\\.dat|\\.cfg' | sort -u | head -60; done"))

print("\n== [3] lfactory.so exported symbols ==")
print(bsh("for f in $(find / -xdev -name 'lfactory.so' 2>/dev/null | head -3); do echo \"### $f\"; nm -D $f 2>/dev/null | grep -aiE 'encrypto|factory|mac|set|get' | head -20; readelf -d $f 2>/dev/null | grep -i needed | head -10; done"))

print("\n== [4] /proc /sys factory nodes ==")
print(bsh("ls -la /proc/gl-factory 2>/dev/null; ls -la /proc/gl-black_white_list/ 2>/dev/null | head -12; find /proc /sys -xdev -iname '*factory*' 2>/dev/null | head -10"))

print("\n== [5] UCI/disk stores holding encrypted macs ==")
print(bsh("uci show 2>/dev/null | grep -iE 'encrypt|lfactory|factory_macs' | head; grep -rliE 'encrypted_mac|factory_macs' /etc /tmp /var 2>/dev/null | head -10"))

print("\n== [6] where does DOTTED gl.mesh.preconfig resolve? ==")
print("-- gate function DEFINITION sites --")
print(bsh("grep -rn 'direct_candidate_allowed' /usr/lib/lua /usr/local/lib/lua /etc /rom 2>/dev/null | grep -vE 'Binary file' | head -20"))
print("-- loader shims --")
print(bsh("ls -la /usr/lib/lua/gl.lua /usr/lib/lua/gl/init.lua /usr/local/lib/lua/5.4/gl.lua /usr/local/lib/lua/5.4/gl/init.lua /usr/lib/lua/gl/mesh/init.lua /usr/local/lib/lua/5.4/gl/mesh/init.lua 2>&1 | head -12"))
print("-- gl-mesh binary embedded preconfig? --")
print(bsh("strings /usr/sbin/gl-mesh 2>/dev/null | grep -aiE 'preconfig|set_encrypted_macs|get_factory_macs|lfactory' | head -20"))
print("-- i1905d binary --")
print(bsh("strings /usr/sbin/i1905d 2>/dev/null | grep -aiE 'preconfig|set_encrypted_macs|get_factory_macs|lfactory' | head -20"))
print("-- /usr/lib/lua/gl/ listing --")
print(bsh("ls -la /usr/lib/lua/gl/ 2>/dev/null | head -40"))

b.close()
print("\nDONE")
