"""Can Beryl change the serial it broadcasts in 1905/BSGS vendor frames?
 1) locate i1905d source (log says i1905d.lua:NNN) + all i1905d config files
 2) grep it for serial/bsgs/alcl/alcl-like fields - is there a serial knob?
 3) uci i1905d / gl-mesh serial-related keys
 4) capture Beryl's OWN 89-3a vendor frames on br-lan - what serial/identity does it actually broadcast?
    (check for GL serial bytes a2831544f5fdb6ed and for any ALCL strings)
 5) ubus: does gl-mesh/i1905d expose a serial setter?"""
import os, sys, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()

rc,out,_ = b.run("find /usr /etc /bin /sbin /opt /www -name 'i1905d*' 2>/dev/null | head -12", timeout=25)
print("==== i1905d files ====")
print(out.strip() or "(none)")

rc,out,_ = b.run("uci show i1905d 2>/dev/null | head -30 || echo '(no i1905d uci)'", timeout=15)
print("\n==== uci i1905d ====")
print(out.strip())

rc,out,_ = b.run("grep -riE 'serial|bsgs|alcl' /etc/config/gl-mesh /etc/config/prplmesh /etc/config/i1905d 2>/dev/null | head -10", timeout=15)
print("\n==== serial/bsgs refs in mesh UCI ====")
print(out.strip() or "(none)")

# grep the actual i1905d lua for serial handling
rc,out,_ = b.run("for f in $(find /usr /etc -name 'i1905d*.lua' 2>/dev/null | head -3); do echo \"### $f\"; grep -aniE 'serial|bsgs|alcl|0b0197|oui' $f | head -25; done", timeout=30)
print("\n==== i1905d.lua serial/bsgs refs ====")
print(out.strip() or "(no lua found / no refs)")

rc,out,_ = b.run("ubus list 2>/dev/null | grep -iE 'i1905|gl-mesh' | head -10", timeout=15)
print("\n==== ubus mesh objects ====")
print(out.strip() or "(none)")

# capture Beryl's own vendor frames on br-lan (where i1905d TX'ed eth1 frames appear)
rc,out,_ = b.run("timeout 25 tcpdump -i br-lan -s 400 -c 60 'ether proto 0x89-3a and not ether src e0:1f:2b' 2>/dev/null | head -c 12000", timeout=60)
dump = out.strip()
print("\n==== Beryl-side 89-3a frames on br-lan (non-195) ====")
print(dump[:3000] if dump else "(nothing captured on br-lan - try eth1/wifi ifaces next)")
if dump:
    alc = sorted(set(re.findall(r"ALCL[A-Za-z0-9]{4,16}", dump)))
    glser = re.findall(r"a2831544f5fdb6ed", dump, re.I)
    print("ALCL strings in Beryl frames:", alc or "(none)")
    print("GL serial a2831544f5fdb6ed present:", bool(glser))
    # per-line: show lines containing 0b0197 (BSGS OUI) with 3 lines context
    lines = dump.splitlines()
    shown = 0
    for i,ln in enumerate(lines):
        if "0b0197" in ln.lower() and shown < 4:
            for j in range(max(0,i-1), min(len(lines), i+2)):
                print("  |", lines[j][:160])
            shown += 1
b.close()
print("\nDONE")
