import os, sys, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
LUA = "/usr/local/lib/lua/5.4/gl/mesh/i1905d.lua"
rc,out,_ = b.run("wc -l %s; head -30 %s" % (LUA, LUA), timeout=15)
print("==== head ====")
print(out.strip())
rc,out,_ = b.run("grep -n -i 'serial' %s | head -20" % LUA, timeout=15)
print("\n==== serial refs ====")
print(out.strip() or "(none)")
rc,out,_ = b.run("grep -n -iE 'alcl|bsgs|0b0197|vendor' %s | head -20" % LUA, timeout=15)
print("\n==== alcl/bsgs/vendor refs ====")
print(out.strip() or "(none)")
rc,out,_ = b.run("grep -n -E 'AP_AUTOCONFIG|0x0004|topology' %s | head -20" % LUA, timeout=15)
print("\n==== msg-type refs ====")
print(out.strip() or "(none)")
# context around first vendor build
rc,out,_ = b.run("grep -n -i 'vendor' %s | head -3" % LUA, timeout=15)
for ln in out.strip().splitlines():
    m = re.match(r"(\d+)", ln)
    if m:
        n = int(m.group(1))
        rc,o2,_ = b.run("sed -n '%d,%dp' %s" % (n, n+45, LUA), timeout=15)
        print("\n---- context @%d ----" % n)
        print(o2[:2200])
        break
# ubus i1905d object methods
rc,out,_ = b.run("ubus call i1905d 2>&1 | head -c 400; echo; ubus -S 2>/dev/null | grep -i i1905d", timeout=20)
print("\n==== ubus i1905d ====")
print(out.strip() or "(none)")
b.close()
print("\nDONE")
