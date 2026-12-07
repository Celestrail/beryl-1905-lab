import os, sys, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
rc,out,_ = b.run("ls -la /usr/local/lib/lua/5.4/gl/mesh/ 2>/dev/null; readlink -f /usr/local/lib/lua/5.4/gl/mesh/i1905d.lua 2>/dev/null", timeout=15)
print("==== dir ====")
print(out.strip() or "(empty)")
for L in ["/rom/usr/local/lib/lua/5.4/gl/mesh/i1905d.lua",
          "/usr/local/lib/lua/5.4/gl/mesh/i1905d.lua"]:
    rc,out,_ = b.run("stat %s 2>&1 | head -3; wc -c %s 2>/dev/null" % (L,L), timeout=15)
    print("\n==== %s ====" % L)
    print(out.strip())
# use the rom path if it has bytes
L = "/rom/usr/local/lib/lua/5.4/gl/mesh/i1905d.lua"
rc,out,_ = b.run("grep -n -i 'serial' %s 2>/dev/null | head -20" % L, timeout=15)
print("\n==== serial refs (%s) ====" % L)
print(out.strip() or "(none)")
rc,out,_ = b.run("grep -n -iE 'alcl|bsgs|0b0197|vendor_specific|VENDOR' %s 2>/dev/null | head -25" % L, timeout=15)
print("\n==== alcl/bsgs/vendor refs ====")
print(out.strip() or "(none)")
rc,out,_ = b.run("grep -n -E 'AP_AUTOCONFIG|TOPOLOGY' %s 2>/dev/null | head -15" % L, timeout=15)
print("\n==== msg-type refs ====")
print(out.strip() or "(none)")
b.close()
print("\nDONE")
