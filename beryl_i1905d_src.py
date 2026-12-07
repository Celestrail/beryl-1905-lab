"""Read i1905d.lua source: find where BSGS/EasyMesh root-claim + serial/OUI payload is built,
and whether the serial is a configurable field or derived (GL SN / MAC / fixed ALCL)."""
import os, sys, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()

rc,out,_ = b.run("wc -l /usr/local/lib/lua/5.4/gl/mesh/i1905d.lua", timeout=15)
print("i1905d.lua lines:", out.strip())

# grep for payload construction: serial / OUI / bsgs / alcl / root / vendor_specific / 0x0004
for pat in ["serial","alcl","ALCL","bsgs","BSGS","0b0197","0b00","oui","OUI","root","vendor_specific","AP_AUTOCONFIG","0x0004","tostring","string.byte"]:
    rc,out,_ = b.run("grep -aniE '%s' /usr/local/lib/lua/5.4/gl/mesh/i1905d.lua | head -12" % re.escape(pat), timeout=15)
    if out.strip():
        print("\n==== refs: %s ====" % pat)
        print(out.strip())
# show the VENDOR payload builder region (around lines that build the 0x0004 frame)
rc,out,_ = b.run("grep -aniE 'vendor|0x0004|tostring|build.*payload|payload.*build|frame' /usr/local/lib/lua/5.4/gl/mesh/i1905d.lua | head -30", timeout=15)
print("\n==== payload builder lines ====")
print(out.strip() or "(none)")
# dump a window around the first 'AP_AUTOCONFIG' or '0x0004' to see structure
rc,out,_ = b.run("grep -aniE 'AP_AUTOCONFIG|vendor_specific' /usr/local/lib/lua/5.4/gl/mesh/i1905d.lua | head -3", timeout=15)
for ln in out.strip().splitlines():
    try:
        n = int(ln.split(":")[0])
        rc,o2,_ = b.run("sed -n '%d,%dp' /usr/local/lib/lua/5.4/gl/mesh/i1905d.lua" % (n, n+40), timeout=15)
        print("\n---- context @%d ----" % n)
        print(o2[:1800])
        break
    except Exception:
        continue
# also check the C module for a serial setter / config path
rc,out,_ = b.run("strings /usr/local/lib/lua/5.4/gl/mesh/i1905c.so 2>/dev/null | grep -iE 'serial|alcl|bsgs|config|uci|serialnum|device_serial' | head -30", timeout=25)
print("\n==== i1905c.so serial/config strings ====")
print(out.strip() or "(none)")
b.close()
print("\nDONE")
