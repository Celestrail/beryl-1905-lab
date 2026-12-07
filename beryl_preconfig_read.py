"""Read the on-disk preconfig module + the gate call-sites on Beryl.
Goal: find where get_factory_macs / direct_candidate_allowed pull their data,
and whether it's a root-writable store (UCI, file, /proc)."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=40):
    rc, out, err = b.run(cmd, timeout=t)
    return (out or "").strip()

print("== [1] gl/mesh_preconfig.lua (FULL) ==")
print(bsh("cat /usr/local/lib/lua/5.4/gl/mesh_preconfig.lua 2>/dev/null | head -c 6000"))

print("\n== [2] direct_candidate_allowed: definition vs call sites ==")
print(bsh("grep -rn 'direct_candidate_allowed' /usr/local/lib/lua/5.4/gl/ 2>/dev/null | head -20"))
print("-- also check C modules for the symbol --")
print(bsh("for f in $(find /usr -name 'i1905c.so' -o -name 'core.so' 2>/dev/null | head -5); do echo \"$f:\"; grep -c 'direct_candidate_allowed' \"$f\" 2>/dev/null; nm -D \"$f\" 2>/dev/null | grep -i 'candidate\\|preconfig\\|factory' | head -10; done"))

print("\n== [3] onbd_controller.lua gate region (lines 280-345) ==")
print(bsh("sed -n '280,345p' /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>/dev/null"))

print("\n== [4] preconfig require + usage in core.lua ==")
print(bsh("grep -n 'preconfig' /usr/local/lib/lua/5.4/gl/mesh/core.lua 2>/dev/null | head -15"))
print(bsh("grep -rn 'preconfig' /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>/dev/null | head -15"))

print("\n== [5] UCI stores mentioning factory_mac / onboarding ==")
print(bsh("uci show 2>/dev/null | grep -iE 'factory_mac|onboarding_policy|preconfig' | head -20"))
print(bsh("grep -rliE 'factory_mac|ONBOARDING_POLICY' /etc/config/ 2>/dev/null | head -10"))

print("\n== [6] any preconfig data file anywhere ==")
print(bsh("find / -xdev -iname '*preconfig*' 2>/dev/null | head -10"))
print(bsh("ls -la /tmp/_meshls.txt 2>/dev/null && cat /tmp/_meshls.txt 2>/dev/null | head -c 1500"))

b.close()
print("\nDONE")
